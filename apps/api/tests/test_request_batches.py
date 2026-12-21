"""Several requests at once: the same rules per request, and one failure never stops the rest."""

import pytest

from app.api.deps import ServiceContainer
from app.core.enums import RequestStatus, RequestType, Severity
from app.core.exceptions import PermissionDeniedError
from app.core.security import Actor
from app.schemas.job_role import JobRoleSchema
from app.schemas.request import AccessRequestSchema, CreateRequestInput
from app.schemas.request_batch import RequestBatchInput
from app.services.seed import FINANCE_MANAGER
from tests.helpers import EVERYTHING

PROCUREMENT_OFFICER = JobRoleSchema(department="Procurement", title="Procurement Officer")


async def _create(container: ServiceContainer, actor: Actor, employee_id: str) -> str:
    leaving = CreateRequestInput(type=RequestType.OFFBOARDING, employee_id=employee_id)
    return (await container.facade.create_request(leaving, actor=actor)).id


async def _create_transfer(container: ServiceContainer, actor: Actor, employee_id: str, to_role: JobRoleSchema) -> str:
    transfer = CreateRequestInput(
        type=RequestType.INTERNAL_TRANSFER, employee_id=employee_id, to_role=to_role, handover_keep_old_access=True
    )
    return (await container.facade.create_request(transfer, actor=actor)).id


async def _get(container: ServiceContainer, request_id: str) -> AccessRequestSchema:
    return await container.facade.get_request(request_id)


def _has_only_warnings(access_request: AccessRequestSchema) -> bool:
    violations = access_request.dry_run.sod_violations if access_request.dry_run else []
    return bool(violations) and all(violation.severity is not Severity.CRITICAL for violation in violations)


async def test_submit_runs_the_dry_run_and_reports_each_request(container: ServiceContainer, hr_manager: Actor) -> None:
    leaving = await _create(container, hr_manager, "E003")
    conflicting = await _create_transfer(container, hr_manager, "E002", FINANCE_MANAGER)

    results = await container.request_batches.submit([leaving, conflicting, "REQ-9999"], actor=hr_manager)

    assert [result.is_successful for result in results] == [True, False, False]
    assert (await _get(container, leaving)).status is RequestStatus.PENDING_HITL
    blocked = await _get(container, conflicting)
    assert blocked.status is RequestStatus.DRY_RUN and blocked.dry_run is not None
    assert results[1].error is not None and "SOD-001" in results[1].error


async def test_approve_executes_each_request_with_its_own_audit(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    request_ids = [await _create(container, hr_manager, employee_id) for employee_id in ("E003", "E006")]
    await container.request_batches.submit(request_ids, actor=hr_manager)

    results = await container.request_batches.approve([*request_ids, "REQ-9999"], actor=it_admin)

    assert [result.is_successful for result in results] == [True, True, False]
    for request_id in request_ids:
        assert (await _get(container, request_id)).status is RequestStatus.EXECUTED
    entries = (await container.audit_logs.list_page(EVERYTHING)).items
    assert {entry.request_id for entry in entries if entry.action == "EXECUTE"} == set(request_ids)


async def test_only_it_admin_approves(container: ServiceContainer, hr_manager: Actor) -> None:
    request_id = await _create(container, hr_manager, "E003")
    await container.request_batches.submit([request_id], actor=hr_manager)

    with pytest.raises(PermissionDeniedError):
        await container.request_batches.approve([request_id], actor=hr_manager)
    assert (await _get(container, request_id)).status is RequestStatus.PENDING_HITL


async def test_a_request_with_a_warning_must_be_reviewed_on_its_own(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    request_id = await _create_transfer(container, hr_manager, "E002", PROCUREMENT_OFFICER)
    await container.request_batches.submit([request_id], actor=hr_manager)
    assert _has_only_warnings(await _get(container, request_id))

    [result] = await container.request_batches.approve([request_id], actor=it_admin)

    assert not result.is_successful
    assert (await _get(container, request_id)).status is RequestStatus.PENDING_HITL


def test_a_request_listed_twice_is_handled_once() -> None:
    assert RequestBatchInput(request_ids=["A", "B", "A"]).request_ids == ["A", "B"]
