"""DriftMonitor keeps the alert list in step with what the systems really hold, also when they change out-of-band."""

import pytest

from app.core.enums import AlertStatus, Severity, SystemType
from app.schemas.account import AccountPermissionSchema
from app.schemas.alert import DriftAlertSchema
from app.schemas.policy import AccessPolicy
from app.services.drift_monitor import DriftMonitor, ScanOutcome
from app.services.events.publisher import AuditEventPublisher
from app.services.policy_catalog import get_seed_policy
from app.services.provisioners.factory import ProvisionerFactory
from app.services.repositories.in_memory import InMemoryDirectoryRepository, InMemoryDriftAlertRepository
from app.services.seed import EMPLOYEES, HOLDINGS, build_seeded_system_store
from tests.helpers import EVERYTHING

GITHUB_ADMIN = AccountPermissionSchema(system=SystemType.GITHUB, resource="acme/payments-service", permission="Admin")
GITHUB_READ = AccountPermissionSchema(system=SystemType.GITHUB, resource="acme/payments-service", permission="Read")
PAYROLL_RUN = AccountPermissionSchema(system=SystemType.ERP, resource="Payroll", permission="Run/Edit")


class _SeedPolicySource:
    def get_active_policy(self) -> AccessPolicy:
        return get_seed_policy()


@pytest.fixture
def provisioners() -> ProvisionerFactory:
    return ProvisionerFactory(build_seeded_system_store())


@pytest.fixture
async def monitor(provisioners: ProvisionerFactory) -> DriftMonitor:
    policy_source = _SeedPolicySource()
    directory = InMemoryDirectoryRepository(list(EMPLOYEES), policy_source, {})
    drift_monitor = DriftMonitor(
        provisioners, directory, policy_source, InMemoryDriftAlertRepository(), AuditEventPublisher()
    )
    await drift_monitor.scan()
    return drift_monitor


async def _alerts_of(monitor: DriftMonitor, employee_id: str) -> list[DriftAlertSchema]:
    return [alert for alert in (await monitor.list_alerts(EVERYTHING)).items if alert.employee.id == employee_id]


async def _revoke_everything(provisioners: ProvisionerFactory, employee_id: str, system: SystemType) -> None:
    provisioner = provisioners.create(system)
    for permission in HOLDINGS[employee_id]:
        if permission.system is system:
            await provisioner.revoke(employee_id, permission)


async def test_a_rescan_without_changes_opens_and_resolves_nothing(monitor: DriftMonitor) -> None:
    assert await monitor.scan() == ScanOutcome(opened=0, resolved=0)


async def test_drift_fixed_out_of_band_is_resolved_on_the_next_scan(
    monitor: DriftMonitor, provisioners: ProvisionerFactory
) -> None:
    await provisioners.create(SystemType.ERP).revoke("E005", PAYROLL_RUN)

    outcome = await monitor.scan()

    assert outcome == ScanOutcome(opened=0, resolved=1)
    assert {alert.status for alert in await _alerts_of(monitor, "E005")} == {AlertStatus.RESOLVED}


async def test_scanning_one_employee_leaves_other_alerts_alone(
    monitor: DriftMonitor, provisioners: ProvisionerFactory
) -> None:
    await provisioners.create(SystemType.ERP).revoke("E005", PAYROLL_RUN)
    await _revoke_everything(provisioners, "E004", SystemType.GITHUB)

    outcome = await monitor.scan_employee("E005")

    assert outcome == ScanOutcome(opened=0, resolved=1)
    github_ghost = next(a for a in await _alerts_of(monitor, "E004") if a.system is SystemType.GITHUB)
    assert github_ghost.status is AlertStatus.OPEN  # fixed too, but only a scan of E004 may close it


async def test_new_access_opens_an_alert_and_riskier_access_raises_it_in_place(
    monitor: DriftMonitor, provisioners: ProvisionerFactory
) -> None:
    github = provisioners.create(SystemType.GITHUB)
    await github.grant("E003", GITHUB_READ)
    assert await monitor.scan_employee("E003") == ScanOutcome(opened=1, resolved=0)
    [opened] = await _alerts_of(monitor, "E003")
    assert (opened.system, opened.severity) == (SystemType.GITHUB, Severity.MEDIUM)

    await github.grant("E003", GITHUB_ADMIN)
    assert await monitor.scan_employee("E003") == ScanOutcome(opened=0, resolved=0)

    [raised] = await _alerts_of(monitor, "E003")
    assert (raised.id, raised.severity, raised.status) == (opened.id, Severity.HIGH, AlertStatus.OPEN)
    assert "Admin" in raised.detail
