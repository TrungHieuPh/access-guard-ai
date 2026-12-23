import asyncio
from datetime import UTC, datetime

import pytest

from app.api.deps import ServiceContainer
from app.core.enums import AlertStatus, DriftKind, RequestType, Severity, SystemType
from app.core.exceptions import NotFoundError
from app.schemas.alert import DriftAlertSchema
from app.services.events.audit_chain import is_audit_chain_intact
from app.services.events.listeners import AuditLogListener
from app.services.events.publisher import DomainEvent, EventType
from app.services.provisioners.base import read_permissions
from app.services.provisioners.factory import ProvisionerFactory
from app.services.provisioning_facade import build_remediation_input
from app.services.repositories.in_memory import InMemoryDriftAlertRepository
from app.services.seed import EMPLOYEES, HOLDINGS, HR_SPECIALIST, build_seeded_system_store
from tests.helpers import EVERYTHING

CONCURRENT_APPENDS = 20


def _alert(alert_id: str, employee_index: int, kind: DriftKind) -> DriftAlertSchema:
    return DriftAlertSchema(
        id=alert_id,
        kind=kind,
        severity=Severity.HIGH,
        employee=EMPLOYEES[employee_index],
        system=SystemType.GITHUB,
        detail="test",
        detected_at=datetime(2026, 12, 21, tzinfo=UTC),
        status=AlertStatus.OPEN,
    )


# ---- InMemoryDriftAlertRepository -------------------------------------------
async def test_alert_ids_are_sequential_and_zero_padded() -> None:
    repository = InMemoryDriftAlertRepository()

    assert [await repository.next_alert_id() for _ in range(3)] == ["ALT-01", "ALT-02", "ALT-03"]


async def test_save_then_get_and_list_in_insertion_order() -> None:
    repository = InMemoryDriftAlertRepository()
    first, second = _alert("ALT-01", 3, DriftKind.GHOST_ACCOUNT), _alert("ALT-02", 4, DriftKind.EXCESS_ACCESS)

    await repository.save(first)
    await repository.save(second)

    assert await repository.get("ALT-02") == second
    assert [alert.id for alert in (await repository.list_page(EVERYTHING)).items] == ["ALT-01", "ALT-02"]


async def test_saving_an_existing_id_replaces_it_in_place() -> None:
    repository = InMemoryDriftAlertRepository()
    await repository.save(_alert("ALT-01", 3, DriftKind.GHOST_ACCOUNT))

    await repository.save(_alert("ALT-01", 3, DriftKind.GHOST_ACCOUNT).model_copy(update={"status": "RESOLVED"}))

    assert [alert.status for alert in (await repository.list_page(EVERYTHING)).items] == [AlertStatus.RESOLVED]


async def test_returned_alerts_are_copies() -> None:
    repository = InMemoryDriftAlertRepository()
    await repository.save(_alert("ALT-01", 3, DriftKind.GHOST_ACCOUNT))

    fetched = await repository.get("ALT-01")
    fetched.status = AlertStatus.RESOLVED

    assert (await repository.get("ALT-01")).status is AlertStatus.OPEN


async def test_unknown_alert_raises_not_found() -> None:
    with pytest.raises(NotFoundError):
        await InMemoryDriftAlertRepository().get("ALT-99")


# ---- read_permissions ---------------------------------------------------------
async def test_read_permissions_merges_all_four_systems() -> None:
    readers = ProvisionerFactory(build_seeded_system_store()).create_all()

    assert await read_permissions(readers, "E005") == HOLDINGS["E005"]
    assert await read_permissions(readers, "E001") == frozenset()
    assert await read_permissions([], "E005") == frozenset()


# ---- build_remediation_input --------------------------------------------------
def test_ghost_account_is_remediated_by_offboarding() -> None:
    remediation = build_remediation_input(_alert("ALT-01", 3, DriftKind.GHOST_ACCOUNT))

    assert remediation.type is RequestType.OFFBOARDING
    assert remediation.employee_id == "E004"
    assert remediation.to_role is None
    assert "ALT-01" in (remediation.reason or "")


def test_excess_access_is_remediated_by_reapplying_the_own_baseline() -> None:
    remediation = build_remediation_input(_alert("ALT-03", 4, DriftKind.EXCESS_ACCESS))

    assert remediation.type is RequestType.INTERNAL_TRANSFER
    assert remediation.to_role == HR_SPECIALIST
    assert remediation.handover_keep_old_access is False


# ---- AuditLogRepository (the configured backend) ------------------------------
async def test_concurrent_audit_appends_keep_one_unbroken_chain(container: ServiceContainer) -> None:
    already_logged = (await container.audit_logs.list_page(EVERYTHING)).total
    listener = AuditLogListener(container.audit_logs)
    events = [DomainEvent(EventType.REQUEST_STATUS_CHANGED, None, f"REQ-{n}") for n in range(CONCURRENT_APPENDS)]

    await asyncio.gather(*(listener.handle(event) for event in events))

    page = await container.audit_logs.list_page(EVERYTHING)
    oldest_first = list(reversed(page.items))
    assert page.total == already_logged + CONCURRENT_APPENDS
    assert len({entry.id for entry in oldest_first}) == page.total
    assert is_audit_chain_intact(oldest_first)
