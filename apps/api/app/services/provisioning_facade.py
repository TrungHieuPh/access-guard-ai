"""Facade pattern: the single entry point API routes call. Hides stores, rule engine, AI explainer and provisioners."""

from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.decorators import audited_admin_action
from app.core.enums import AuditAction, AuditOutcome, RequestEvent, RequestStatus, RequestType
from app.core.exceptions import InvalidRequestError, SodConflictBlockedError
from app.core.security import Actor
from app.schemas.account import AccountPermissionSchema
from app.schemas.request import AccessRequestSchema, CreateRequestInput, DryRunResultSchema, JobRoleSchema
from app.services.ai.risk_explainer import RiskExplainer, RiskSubject
from app.services.commands.access_change import AccessChangeCommand
from app.services.commands.report_builder import DryRunReport, DryRunReportBuilder
from app.services.commands.state_machine import AccessRequestStateMachine
from app.services.events.publisher import AuditEventPublisher, DomainEvent, EventType
from app.services.provisioners.base import BaseProvisioner
from app.services.provisioners.factory import ProvisionerFactory
from app.services.repositories import AccessRequestRepository, DirectoryRepository, SnapshotRepository
from app.services.rule_engine.blast_radius import build_blast_radius
from app.services.rule_engine.role_baseline import annotate_planned_changes, resolve_target_permissions
from app.services.rule_engine.sod import evaluate_sod_conflicts

PermissionSet = frozenset[AccountPermissionSchema]


@dataclass(frozen=True)
class _ChangePlan:
    """The command for one request plus the rule-engine findings about it (no AI yet)."""

    command: AccessChangeCommand
    report_builder: DryRunReportBuilder


async def _read_current_permissions(provisioners: list[BaseProvisioner], employee_id: str) -> PermissionSet:
    current: set[AccountPermissionSchema] = set()
    for provisioner in provisioners:
        current |= await provisioner.list_accounts(employee_id)
    return frozenset(current)


def _summarise_report(report: DryRunReport) -> str:
    counts = {action: 0 for action in ("ADD", "KEEP", "REVOKE")}
    for change in report.changes:
        counts[change.action.value] += 1
    return (
        f"+{counts['ADD']} thêm, ={counts['KEEP']} giữ, -{counts['REVOKE']} thu hồi; "
        f"{len(report.sod_violations)} xung đột SoD; {len(report.blast_radius)} tài nguyên bị ảnh hưởng"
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
        snapshots: SnapshotRepository,
    ) -> None:
        self.provisioner_factory = provisioner_factory
        self.state_machine = state_machine
        self.risk_explainer = risk_explainer
        self.event_publisher = event_publisher
        self._access_requests = access_requests
        self._directory = directory
        self._snapshots = snapshots

    # ---- read ----------------------------------------------------------------
    async def list_requests(self) -> list[AccessRequestSchema]:
        return await self._access_requests.list_newest_first()

    async def get_request(self, request_id: str) -> AccessRequestSchema:
        return await self._access_requests.get(request_id)

    # ---- HR_MANAGER and IT_ADMIN ---------------------------------------------
    async def create_request(self, request_input: CreateRequestInput, *, actor: Actor) -> AccessRequestSchema:
        """Creates a DRAFT. Nothing is provisioned here."""
        employee = await self._directory.get_employee(request_input.employee_id)
        to_role = await self._resolve_target_role(request_input)
        is_transfer = request_input.type is RequestType.INTERNAL_TRANSFER
        access_request = AccessRequestSchema(
            id=await self._access_requests.next_request_id(),
            type=request_input.type,
            status=RequestStatus.DRAFT,
            employee=employee.model_copy(),
            from_role=None if request_input.type is RequestType.ONBOARDING else employee.job_role,
            to_role=to_role,
            handover_keep_old_access=is_transfer and request_input.handover_keep_old_access,
            reason=request_input.reason,
            created_by=actor.name,
            created_at=datetime.now(UTC),
        )
        await self._access_requests.save(access_request)
        detail = f"{access_request.type} cho {employee.full_name}"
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

    # ---- IT_ADMIN only (HITL), audited by the decorator -----------------------
    @audited_admin_action(AuditAction.EXECUTE)
    async def approve_and_execute(self, request_id: str, *, actor: Actor) -> AccessRequestSchema:
        """PENDING_HITL -> EXECUTED. Re-checks SoD on live state, refuses CRITICAL, persists the snapshot."""
        access_request = await self._access_requests.get(request_id)
        next_status = self.state_machine.next_status(access_request.status, RequestEvent.APPROVE)
        plan = await self._plan_changes(access_request)
        blocking_rule_ids = [v.rule_id for v in plan.report_builder.build().sod_violations if v.is_blocking]
        if blocking_rule_ids:
            raise SodConflictBlockedError(f"Bị Rule Engine chặn do xung đột CRITICAL: {', '.join(blocking_rule_ids)}.")
        snapshot = await plan.command.execute()
        await self._snapshots.save(request_id, snapshot)
        access_request.status = next_status
        await self._access_requests.save(access_request)
        return access_request

    @audited_admin_action(AuditAction.REJECT)
    async def reject_request(self, request_id: str, *, actor: Actor) -> AccessRequestSchema:
        """PENDING_HITL -> REJECTED."""
        return await self._move(request_id, RequestEvent.REJECT)

    @audited_admin_action(AuditAction.ROLLBACK)
    async def rollback_request(self, request_id: str, *, actor: Actor) -> AccessRequestSchema:
        """EXECUTED -> ROLLED_BACK, by replaying the persisted snapshot through Command.rollback."""
        access_request = await self._access_requests.get(request_id)
        next_status = self.state_machine.next_status(access_request.status, RequestEvent.ROLLBACK)
        snapshot = await self._snapshots.get(request_id)
        command = AccessChangeCommand(access_request.employee.id, frozenset(), self.provisioner_factory.create_all())
        await command.rollback(snapshot)
        access_request.status = next_status
        await self._access_requests.save(access_request)
        return access_request

    # ---- helpers -------------------------------------------------------------
    async def _resolve_target_role(self, request_input: CreateRequestInput) -> JobRoleSchema | None:
        if request_input.type is RequestType.OFFBOARDING:
            return None
        if request_input.to_role is None:
            raise InvalidRequestError(f"Yêu cầu {request_input.type} phải có vai trò đích (to_role).")
        await self._directory.get_role_baseline(request_input.to_role)  # raises NotFoundError for unknown roles
        return request_input.to_role

    async def _baseline_of(self, job_role: JobRoleSchema | None) -> PermissionSet:
        return await self._directory.get_role_baseline(job_role) if job_role else frozenset()

    async def _plan_changes(self, access_request: AccessRequestSchema) -> _ChangePlan:
        employee_id = access_request.employee.id
        provisioners = self.provisioner_factory.create_all()
        current = await _read_current_permissions(provisioners, employee_id)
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
            .with_sod_violations(evaluate_sod_conflicts(target))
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
