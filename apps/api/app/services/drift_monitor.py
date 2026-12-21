"""Keeps the drift alerts in step with the live state of the four systems.

Reads holdings through the provisioners (read-only), asks the rule engine for findings, then reconciles:
a new finding opens an alert, a finding that disappeared resolves its alert. It never changes permissions;
fixing drift goes through a normal access request (dry-run -> HITL -> execute).
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from app.core.enums import AlertStatus, AuditAction, AuditOutcome, DriftKind, SystemType
from app.schemas.account import AccountPermissionSchema
from app.schemas.alert import DriftAlertSchema
from app.services.events.publisher import AuditEventPublisher, DomainEvent, EventType
from app.services.provisioners.base import read_permissions
from app.services.provisioners.factory import ProvisionerFactory
from app.services.repositories import ActivePolicySource, DirectoryRepository, DriftAlertRepository
from app.services.rule_engine.drift import DriftFinding, detect_access_drift

DRIFT_DETECTOR_ACTOR = "drift-detector"
SYSTEM_ROLE = "SYSTEM"

AlertKey = tuple[str, SystemType, DriftKind]
PermissionSet = frozenset[AccountPermissionSchema]


def _key_of(item: DriftFinding | DriftAlertSchema) -> AlertKey:
    employee_id = item.employee_id if isinstance(item, DriftFinding) else item.employee.id
    return (employee_id, item.system, item.kind)


@dataclass(frozen=True)
class ScanOutcome:
    opened: int
    resolved: int

    @property
    def has_changes(self) -> bool:
        return self.opened > 0 or self.resolved > 0


class DriftMonitor:
    def __init__(
        self,
        provisioner_factory: ProvisionerFactory,
        directory: DirectoryRepository,
        policy_source: ActivePolicySource,
        alerts: DriftAlertRepository,
        event_publisher: AuditEventPublisher,
    ) -> None:
        self._provisioner_factory = provisioner_factory
        self._directory = directory
        self._policy_source = policy_source
        self._alerts = alerts
        self._event_publisher = event_publisher
        self._has_scanned = False

    async def list_alerts(self) -> list[DriftAlertSchema]:
        if not self._has_scanned:
            await self.scan()
        return await self._alerts.list_all()

    async def get_alert(self, alert_id: str) -> DriftAlertSchema:
        return await self._alerts.get(alert_id)

    async def scan(self) -> ScanOutcome:
        findings = detect_access_drift(
            await self._directory.list_employees(),
            await self._read_holdings(),
            self._policy_source.get_active_policy(),
        )
        outcome = await self._reconcile(findings)
        self._has_scanned = True
        if outcome.has_changes:
            await self._publish_scan(outcome)
        return outcome

    async def link_remediation(self, alert: DriftAlertSchema, request_id: str) -> None:
        """One request fixes every open alert of the same kind for that employee (e.g. ghost on GitHub + Jira)."""
        for other in await self._alerts.list_all():
            is_same_problem = other.employee.id == alert.employee.id and other.kind is alert.kind
            if is_same_problem and other.status is AlertStatus.OPEN:
                await self._save_status(other, AlertStatus.REMEDIATING, request_id)

    async def release_remediation(self, request_id: str) -> None:
        """The linked request was rejected: its alerts are open again and can be remediated anew."""
        for alert in await self._alerts.list_all():
            if alert.remediation_request_id == request_id and alert.status is AlertStatus.REMEDIATING:
                await self._save_status(alert, AlertStatus.OPEN, None)

    # ---- helpers -------------------------------------------------------------
    async def _read_holdings(self) -> dict[str, PermissionSet]:
        readers = self._provisioner_factory.create_all()
        employees = await self._directory.list_employees()
        return {employee.id: await read_permissions(readers, employee.id) for employee in employees}

    async def _reconcile(self, findings: list[DriftFinding]) -> ScanOutcome:
        open_alerts = {_key_of(alert): alert for alert in await self._alerts.list_all() if alert.is_open}
        found_keys = {_key_of(finding) for finding in findings}
        opened = 0
        for finding in findings:
            existing = open_alerts.get(_key_of(finding))
            if existing is None:
                await self._open_alert(finding)
                opened += 1
            elif (existing.severity, existing.detail) != (finding.severity, finding.detail):
                updated = existing.model_copy(update={"severity": finding.severity, "detail": finding.detail})
                await self._alerts.save(updated)
        gone = [alert for key, alert in open_alerts.items() if key not in found_keys]
        for alert in gone:
            await self._save_status(alert, AlertStatus.RESOLVED, alert.remediation_request_id)
        return ScanOutcome(opened=opened, resolved=len(gone))

    async def _open_alert(self, finding: DriftFinding) -> None:
        alert = DriftAlertSchema(
            id=await self._alerts.next_alert_id(),
            kind=finding.kind,
            severity=finding.severity,
            employee=await self._directory.get_employee(finding.employee_id),
            system=finding.system,
            detail=finding.detail,
            detected_at=datetime.now(UTC),
            status=AlertStatus.OPEN,
        )
        await self._alerts.save(alert)

    async def _save_status(self, alert: DriftAlertSchema, status: AlertStatus, request_id: str | None) -> None:
        await self._alerts.save(alert.model_copy(update={"status": status, "remediation_request_id": request_id}))

    async def _publish_scan(self, outcome: ScanOutcome) -> None:
        payload: dict[str, object] = {
            "action": AuditAction.DRIFT_SCAN,
            "outcome": AuditOutcome.SUCCEEDED,
            "role": SYSTEM_ROLE,
            "actor_name": DRIFT_DETECTOR_ACTOR,
            "detail": f"{outcome.opened} cảnh báo ghost account / access drift mới, {outcome.resolved} đã hết",
        }
        await self._event_publisher.publish(
            DomainEvent(EventType.DRIFT_SCAN_COMPLETED, actor_id=None, request_id=None, payload=payload)
        )
