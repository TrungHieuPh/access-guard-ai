"""Executing or rolling back a request keeps the HR record in step with the permissions."""

from app.api.deps import ServiceContainer
from app.core.enums import EmployeeStatus, RequestType
from app.core.security import Actor
from app.schemas.request import CreateRequestInput, EmployeeSchema
from app.services.rule_engine.employee_record import resolve_employee_after_execution
from app.services.seed import ACCOUNTANT, FINANCE_MANAGER, SOFTWARE_ENGINEER, TECH_LEAD
from tests.helpers import EVERYTHING

PROMOTE_CHAU = CreateRequestInput(type=RequestType.INTERNAL_TRANSFER, employee_id="E002", to_role=FINANCE_MANAGER)


async def _execute(
    container: ServiceContainer, request_input: CreateRequestInput, hr_manager: Actor, it_admin: Actor
) -> str:
    facade = container.facade
    request_id = (await facade.create_request(request_input, actor=hr_manager)).id
    await facade.preview_dry_run(request_id, actor=hr_manager)
    await facade.submit_request(request_id, actor=hr_manager)
    await facade.approve_and_execute(request_id, actor=it_admin)
    return request_id


async def _open_alert_employee_ids(container: ServiceContainer) -> set[str]:
    return {alert.employee.id for alert in (await container.facade.list_alerts(EVERYTHING)).items if alert.is_open}


def test_resolved_record_per_request_type() -> None:
    employee = EmployeeSchema(
        id="E1",
        full_name="A",
        email="a@x.vn",
        department="Engineering",
        title="Tech Lead",
        status=EmployeeStatus.TERMINATED,
    )

    rehired = resolve_employee_after_execution(employee, RequestType.ONBOARDING, SOFTWARE_ENGINEER)
    assert (rehired.job_role, rehired.status) == (SOFTWARE_ENGINEER, EmployeeStatus.ACTIVE)

    left = resolve_employee_after_execution(rehired, RequestType.OFFBOARDING, None)
    assert (left.job_role, left.status) == (SOFTWARE_ENGINEER, EmployeeStatus.TERMINATED)
    assert employee.job_role == TECH_LEAD, "the input must not be mutated"


async def test_transfer_updates_the_role_and_raises_no_false_drift(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    alerts_before = await _open_alert_employee_ids(container)
    request_id = await _execute(container, PROMOTE_CHAU, hr_manager, it_admin)

    assert (await container.directory.get_employee("E002")).job_role == FINANCE_MANAGER
    assert await _open_alert_employee_ids(container) == alerts_before

    await container.facade.rollback_request(request_id, actor=it_admin)

    assert (await container.directory.get_employee("E002")).job_role == ACCOUNTANT
    assert await _open_alert_employee_ids(container) == alerts_before


async def test_offboarding_terminates_and_rollback_reactivates(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    offboard_huy = CreateRequestInput(type=RequestType.OFFBOARDING, employee_id="E003")
    request_id = await _execute(container, offboard_huy, hr_manager, it_admin)
    assert (await container.directory.get_employee("E003")).status is EmployeeStatus.TERMINATED

    await container.facade.rollback_request(request_id, actor=it_admin)
    assert (await container.directory.get_employee("E003")).status is EmployeeStatus.ACTIVE


async def test_rolling_back_a_ghost_cleanup_keeps_the_employee_terminated(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    offboard_tung = CreateRequestInput(type=RequestType.OFFBOARDING, employee_id="E004")
    request_id = await _execute(container, offboard_tung, hr_manager, it_admin)

    await container.facade.rollback_request(request_id, actor=it_admin)

    assert (await container.directory.get_employee("E004")).status is EmployeeStatus.TERMINATED
    assert "E004" in await _open_alert_employee_ids(container)


async def test_directory_hands_out_copies(container: ServiceContainer) -> None:
    (await container.directory.get_employee("E001")).title = "CEO"

    assert (await container.directory.get_employee("E001")).title == "Software Engineer"
