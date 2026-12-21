"""Facade pattern: the single entry point API routes call. Hides stores, rule engine, AI explainer and provisioners."""

from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.decorators import audited_admin_action
from app.core.enums import AuditAction, AuditOutcome, DriftKind, RequestEvent, RequestStatus, RequestType
from app.core.exceptions import (
    InvalidRequestError,
    InvalidStateTransitionError,
    SodConflictBlockedError,
    StaleRevisionError,
)
from app.core.security import Actor
from app.schemas.account import AccountPermissionSchema
from app.schemas.alert import DriftAlertPageSchema, DriftAlertSchema
from app.schemas.page import Page, PageQuery
from app.schemas.request import AccessRequestSchema, CreateRequestInput, DryRunResultSchema, JobRoleSchema
from app.services.ai.risk_explainer import RiskExplainer, RiskSubject
from app.services.commands.access_change import AccessChangeCommand
from app.services.commands.base import ExecutionSnapshot
from app.services.commands.report_builder import DryRunReport, DryRunReportBuilder
from app.services.commands.state_machine import AccessRequestStateMachine
from app.services.drift_monitor import DriftMonitor
from app.services.events.publisher import AuditEventPublisher, DomainEvent, EventType
from app.services.provisioners.base import read_permissions
from app.services.provisioners.factory import ProvisionerFactory
from app.services.repositories import (
    AccessRequestRepository,
    ActivePolicySource,
    DirectoryRepository,
    SnapshotRepository,
)
from app.services.rule_engine.blast_radius import build_blast_radius
from app.services.rule_engine.employee_record import resolve_employee_after_execution
from app.services.rule_engine.role_baseline import annotate_planned_changes, resolve_target_permissions
from app.services.rule_engine.sod import evaluate_sod_conflicts

PermissionSet = frozenset[AccountPermissionSchema]

SIMULATION_LABEL = "SIMULATION"


@dataclass(frozen=True)
class _ChangePlan:
    """The command for one request plus the rule-engine findings about it (no AI yet)."""

    command: AccessChangeCommand
    report_builder: DryRunReportBuilder


def build_remediation_input(alert: DriftAlertSchema) -> CreateRequestInput:
    """Ghost account -> offboarding; excess access -> re-apply the employee's own role baseline."""
    if alert.kind is DriftKind.GHOST_ACCOUNT:
        return CreateRequestInput(
            type=RequestType.OFFBOARDING,
            employee_id=alert.employee.id,
            reason=f"Thu hồi ghost account ({alert.id})",
        )
    return CreateRequestInput(
        type=RequestType.INTERNAL_TRANSFER,
        employee_id=alert.employee.id,
        to_role=alert.employee.job_role,
        handover_keep_old_access=False,
        reason=f"Đưa quyền về baseline vai trò, khắc phục drift ({alert.id})",
    )


def _summarise_report(report: DryRunReport) -> str:
    counts = {action: 0 for action in ("ADD", "KEEP", "REVOKE")}
    for change in report.changes:
        counts[change.action.value] += 1
    return (
        f"+{counts['ADD']} thêm, ={counts['KEEP']} giữ, -{counts['REVOKE']} thu hồi; "
        f"{len(report.sod_violations)} xung đột SoD; {len(report.blast_radius)} tài nguyên bị ảnh hưởng"
    )


def _require_safe_and_reviewed(report: DryRunReport, reviewed: DryRunResultSchema | None) -> None:
    """The approver decided on `reviewed`; if rules or holdings moved since, running the new plan would bypass them."""
    blocking_rule_ids = [violation.rule_id for violation in report.sod_violations if violation.is_blocking]
    if blocking_rule_ids:
        raise SodConflictBlockedError(f"Bị Rule Engine chặn do xung đột CRITICAL: {', '.join(blocking_rule_ids)}.")
    current = DryRunResultSchema.from_report(report, datetime.now(UTC))
    if reviewed is None or (current.diff, current.sod_violations) != (reviewed.diff, reviewed.sod_violations):
        raise StaleRevisionError(
            "Luật hoặc quyền hiện có đã thay đổi sau lần dry-run, nên kế hoạch không còn đúng như bản đã xem. "
            "Hãy từ chối yêu cầu này và tạo yêu cầu mới."
        )


class ProvisioningFacade:
    def __init__(
        self,
        provisioner_factory: ProvisionerFactory,
        state_machine: AccessRequestStateMachine,
        risk_explainer: RiskExplainer,
        event_publisher: AuditEventPublisher,
        access_requests: AccessRequestRepository,
        directory: DirectoryRepository,
        policy_source: ActivePolicySource,
        snapshots: SnapshotRepository,
        drift_monitor: DriftMonitor,
    ) -> None:
        self.provisioner_factory = provisioner_factory
        self.state_machine = state_machine
        self.risk_explainer = risk_explainer
        self.event_publisher = event_publisher
        self._access_requests = access_requests
        self._directory = directory
        self._policy_source = policy_source
        self._snapshots = snapshots
        self._drift_monitor = drift_monitor

    # ---- read ----------------------------------------------------------------
    async def list_requests(self, query: PageQuery) -> Page[AccessRequestSchema]:
        return await self._access_requests.list_page(query)

    async def get_request(self, request_id: str) -> AccessRequestSchema:
        return await self._access_requests.get(request_id)

    async def list_current_permissions(self, employee_id: str) -> PermissionSet:
        return await read_permissions(self.provisioner_factory.create_all(), employee_id)

    async def simulate_change(self, request_input: CreateRequestInput) -> DryRunResultSchema:
        """What a request would do, without storing one: same diff, SoD and blast radius as preview_dry_run, no AI."""
        plan = await self._plan_changes(await self._build_draft(request_input, created_by=SIMULATION_LABEL))
        return DryRunResultSchema.from_report(plan.report_builder.build(), datetime.now(UTC))

    async def list_alerts(self, query: PageQuery) -> DriftAlertPageSchema:
        return await self._drift_monitor.list_alerts(query)

    async def scan_drift(self) -> None:
        """Everyone in the company. Executing or rolling back a request checks only the person it is about."""
        await self._drift_monitor.scan()

    # ---- HR_MANAGER and IT_ADMIN ---------------------------------------------
    async def create_request(self, request_input: CreateRequestInput, *, actor: Actor) -> AccessRequestSchema:
        """Creates a DRAFT. Nothing is provisioned here."""
        draft = await self._build_draft(request_input, created_by=actor.name)
        access_request = draft.model_copy(update={"id": await self._access_requests.next_request_id()})
        await self._access_requests.save(access_request)
        detail = f"{access_request.type} cho {access_request.employee.full_name}"
        await self._record(AuditAction.CREATE_REQUEST, access_request.id, actor, detail)
        return access_request

    async def preview_dry_run(self, request_id: str, *, actor: Actor) -> AccessRequestSchema:
        """DRAFT/DRY_RUN -> DRY_RUN. Read-only on the systems: diff, SoD, blast radius, then the AI explanation."""
        access_request = await self._access_requests.get(request_id)
        next_status = self.state_machine.next_status(access_request.status, RequestEvent.RUN_DRY_RUN)
        plan = await self._plan_changes(access_request)
        findings = plan.report_builder.build()
        subject = RiskSubject(
            employee_name=access_request.employee.full_name,
            request_type=access_request.type,
            is_keeping_old_access=access_request.handover_keep_old_access,
        )
        explanation = await self.risk_explainer.explain_risk(
            subject, list(findings.sod_violations), list(findings.blast_radius)
        )
        report = plan.report_builder.with_ai_explanation(explanation).build()
        access_request.dry_run = DryRunResultSchema.from_report(report, datetime.now(UTC))
        access_request.status = next_status
        await self._access_requests.save(access_request)
        await self._record(AuditAction.RUN_DRY_RUN, request_id, actor, _summarise_report(report))
        return access_request

    async def submit_request(self, request_id: str, *, actor: Actor) -> AccessRequestSchema:
        """DRY_RUN -> PENDING_HITL. From here only an IT_ADMIN can move the request."""
        access_request = await self._move(request_id, RequestEvent.SUBMIT_FOR_APPROVAL)
        await self._record(AuditAction.SUBMIT_FOR_APPROVAL, request_id, actor, "Chờ IT_ADMIN duyệt")
        return access_request

    async def remediate_alert(self, alert_id: str, *, actor: Actor) -> AccessRequestSchema:
        """Turns an alert into a DRAFT request. The fix itself still needs dry-run and IT_ADMIN approval."""
        alert = await self._drift_monitor.get_alert(alert_id)
        if alert.remediation_request_id is not None:
            return await self._access_requests.get(alert.remediation_request_id)
        if not alert.is_open:
            raise InvalidStateTransitionError(f"Cảnh báo {alert_id} đã được xử lý.")
        access_request = await self.create_request(build_remediation_input(alert), actor=actor)
        await self._drift_monitor.link_remediation(alert, access_request.id)
        detail = f"Tạo từ cảnh báo {alert.id} ({alert.kind})"
        await self._record(AuditAction.REMEDIATE_ALERT, access_request.id, actor, detail)
        return access_request

    # ---- IT_ADMIN only (HITL), audited by the decorator -----------------------
    @audited_admin_action(AuditAction.EXECUTE)
    async def approve_and_execute(self, request_id: str, *, actor: Actor) -> AccessRequestSchema:
        """PENDING_HITL -> EXECUTED. Re-checks SoD and the plan on live state and rules, persists the snapshot."""
        access_request = await self._access_requests.get(request_id)
        next_status = self.state_machine.next_status(access_request.status, RequestEvent.APPROVE)
        plan = await self._plan_changes(access_request)
        _require_safe_and_reviewed(plan.report_builder.build(), access_request.dry_run)
        employee = await self._directory.get_employee(access_request.employee.id)
        snapshot = ExecutionSnapshot(permissions=await plan.command.execute(), employee=employee)
        await self._snapshots.save(request_id, snapshot)
        # Before the scan: drift is measured against the new role, not the one the employee just left.
        await self._directory.save_employee(
            resolve_employee_after_execution(employee, access_request.type, access_request.to_role)
        )
        access_request.status = next_status
        await self._access_requests.save(access_request)
        await self._drift_monitor.scan_employee(access_request.employee.id)
        return access_request

    @audited_admin_action(AuditAction.REJECT)
    async def reject_request(self, request_id: str, *, actor: Actor) -> AccessRequestSchema:
        """PENDING_HITL -> REJECTED. Alerts waiting on this request can be remediated again."""
        access_request = await self._move(request_id, RequestEvent.REJECT)
        await self._drift_monitor.release_remediation(access_request.employee.id, request_id)
        return access_request

    @audited_admin_action(AuditAction.ROLLBACK)
    async def rollback_request(self, request_id: str, *, actor: Actor) -> AccessRequestSchema:
        """EXECUTED -> ROLLED_BACK, by replaying the persisted snapshot through Command.rollback."""
        access_request = await self._access_requests.get(request_id)
        next_status = self.state_machine.next_status(access_request.status, RequestEvent.ROLLBACK)
        snapshot = await self._snapshots.get(request_id)
        command = AccessChangeCommand(access_request.employee.id, frozenset(), self.provisioner_factory.create_all())
        await command.rollback(snapshot.permissions)
        await self._directory.save_employee(snapshot.employee)
        access_request.status = next_status
        await self._access_requests.save(access_request)
        await self._drift_monitor.scan_employee(access_request.employee.id)
        return access_request

    # ---- helpers -------------------------------------------------------------
    async def _build_draft(self, request_input: CreateRequestInput, *, created_by: str) -> AccessRequestSchema:
        """Validates the input against the directory. The result is not stored and has no real id yet."""
        employee = await self._directory.get_employee(request_input.employee_id)
        to_role = await self._resolve_target_role(request_input, employee.job_role)
        is_transfer = request_input.type is RequestType.INTERNAL_TRANSFER
        return AccessRequestSchema(
            id=SIMULATION_LABEL,
            type=request_input.type,
            status=RequestStatus.DRAFT,
            employee=employee,
            from_role=None if request_input.type is RequestType.ONBOARDING else employee.job_role,
            to_role=to_role,
            handover_keep_old_access=is_transfer and request_input.handover_keep_old_access,
            reason=request_input.reason,
            created_by=created_by,
            created_at=datetime.now(UTC),
        )

    async def _resolve_target_role(
        self, request_input: CreateRequestInput, own_role: JobRoleSchema
    ) -> JobRoleSchema | None:
        if request_input.type is RequestType.OFFBOARDING:
            return None
        if request_input.to_role is None:
            raise InvalidRequestError(f"Yêu cầu {request_input.type} phải có vai trò đích (to_role).")
        await self._directory.get_role_baseline(request_input.to_role)  # raises NotFoundError for unknown roles
        # Drift remediation re-applies the employee's own role, which must work even after the role was disabled.
        is_own_role = request_input.type is RequestType.INTERNAL_TRANSFER and request_input.to_role == own_role
        if not is_own_role and request_input.to_role not in await self._directory.list_job_roles():
            raise InvalidRequestError(f"Vai trò {request_input.to_role.title} đã tắt trong bộ luật đang hiệu lực.")
        return request_input.to_role

    async def _baseline_of(self, job_role: JobRoleSchema | None) -> PermissionSet:
        return await self._directory.get_role_baseline(job_role) if job_role else frozenset()

    async def _plan_changes(self, access_request: AccessRequestSchema) -> _ChangePlan:
        employee_id = access_request.employee.id
        provisioners = self.provisioner_factory.create_all()
        current = await read_permissions(provisioners, employee_id)
        target_baseline = await self._baseline_of(access_request.to_role)
        previous_baseline = await self._baseline_of(access_request.from_role)
        target = resolve_target_permissions(
            access_request.type, current, target_baseline, access_request.handover_keep_old_access
        )
        command = AccessChangeCommand(employee_id, target, provisioners)
        changes = annotate_planned_changes(
            await command.dry_run(), access_request.type, target_baseline, previous_baseline
        )
        owned_assets = await self._directory.list_owned_assets(employee_id)
        report_builder = (
            DryRunReportBuilder()
            .with_changes(changes)
            .with_sod_violations(evaluate_sod_conflicts(target, self._policy_source.get_active_policy().sod_rules))
            .with_blast_radius(build_blast_radius(changes, owned_assets))
        )
        return _ChangePlan(command, report_builder)

    async def _move(self, request_id: str, event: RequestEvent) -> AccessRequestSchema:
        access_request = await self._access_requests.get(request_id)
        access_request.status = self.state_machine.next_status(access_request.status, event)
        await self._access_requests.save(access_request)
        return access_request

    async def _record(self, action: AuditAction, request_id: str, actor: Actor, detail: str) -> None:
        payload: dict[str, object] = {
            "action": action,
            "outcome": AuditOutcome.SUCCEEDED,
            "role": actor.role,
            "actor_name": actor.name,
            "detail": detail,
        }
        await self.event_publisher.publish(
            DomainEvent(
                EventType.REQUEST_STATUS_CHANGED, actor_id=actor.user_id, request_id=request_id, payload=payload
            )
        )
