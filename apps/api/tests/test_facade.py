import pytest

from app.api.deps import ServiceContainer
from app.core.enums import ChangeAction, RequestStatus, RequestType
from app.core.exceptions import (
    InvalidRequestError,
    InvalidStateTransitionError,
    NotFoundError,
    PermissionDeniedError,
    SodConflictBlockedError,
)
from app.core.security import Actor
from app.schemas.account import AccountPermissionSchema
from app.schemas.request import AccessRequestSchema, CreateRequestInput
from app.services.events.audit_chain import is_audit_chain_intact
from app.services.seed import FINANCE_MANAGER, HOLDINGS, ROLE_BASELINES, SOFTWARE_ENGINEER
from tests.helpers import EVERYTHING

OFFBOARD_HUY = CreateRequestInput(type=RequestType.OFFBOARDING, employee_id="E003", reason="Nghỉ việc")
ONBOARD_AN = CreateRequestInput(type=RequestType.ONBOARDING, employee_id="E001", to_role=SOFTWARE_ENGINEER)
PROMOTE_CHAU_WITH_HANDOVER = CreateRequestInput(
    type=RequestType.INTERNAL_TRANSFER, employee_id="E002", to_role=FINANCE_MANAGER, handover_keep_old_access=True
)


async def _held_permissions(container: ServiceContainer, employee_id: str) -> frozenset[AccountPermissionSchema]:
    held: set[AccountPermissionSchema] = set()
    for provisioner in container.facade.provisioner_factory.create_all():
        held |= await provisioner.list_accounts(employee_id)
    return frozenset(held)


async def _audit_actions(container: ServiceContainer) -> list[str]:
    return [entry.action for entry in reversed((await container.audit_logs.list_page(EVERYTHING)).items)]


async def _create_pending(
    container: ServiceContainer, request_input: CreateRequestInput, actor: Actor
) -> AccessRequestSchema:
    created = await container.facade.create_request(request_input, actor=actor)
    await container.facade.preview_dry_run(created.id, actor=actor)
    return await container.facade.submit_request(created.id, actor=actor)


async def test_offboarding_flow_executes_then_rolls_back(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    facade = container.facade
    created = await facade.create_request(OFFBOARD_HUY, actor=hr_manager)
    assert created.status is RequestStatus.DRAFT
    assert created.from_role == SOFTWARE_ENGINEER and created.to_role is None

    previewed = await facade.preview_dry_run(created.id, actor=hr_manager)
    assert previewed.status is RequestStatus.DRY_RUN
    assert previewed.dry_run is not None
    assert {item.action for item in previewed.dry_run.diff} == {ChangeAction.REVOKE}
    assert len(previewed.dry_run.diff) == len(HOLDINGS["E003"])
    assert len(previewed.dry_run.blast_radius) == 6
    assert previewed.dry_run.ai_explanation is not None
    assert await _held_permissions(container, "E003") == HOLDINGS["E003"], "dry-run must not mutate"

    await facade.submit_request(created.id, actor=hr_manager)
    executed = await facade.approve_and_execute(created.id, actor=it_admin)
    assert executed.status is RequestStatus.EXECUTED
    assert await _held_permissions(container, "E003") == frozenset()

    rolled_back = await facade.rollback_request(created.id, actor=it_admin)
    assert rolled_back.status is RequestStatus.ROLLED_BACK
    assert await _held_permissions(container, "E003") == HOLDINGS["E003"]

    assert await _audit_actions(container) == [
        "DRIFT_SCAN",
        "CREATE_REQUEST",
        "RUN_DRY_RUN",
        "SUBMIT_FOR_APPROVAL",
        "EXECUTE",
        "ROLLBACK",
    ]


async def test_onboarding_grants_the_role_baseline(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    pending = await _create_pending(container, ONBOARD_AN, hr_manager)
    assert pending.from_role is None
    assert pending.dry_run is not None and pending.dry_run.ai_explanation is None

    await container.facade.approve_and_execute(pending.id, actor=it_admin)

    assert await _held_permissions(container, "E001") == ROLE_BASELINES[SOFTWARE_ENGINEER]


async def test_hr_manager_cannot_approve_and_the_denial_is_audited(
    container: ServiceContainer, hr_manager: Actor
) -> None:
    pending = await _create_pending(container, OFFBOARD_HUY, hr_manager)

    with pytest.raises(PermissionDeniedError):
        await container.facade.approve_and_execute(pending.id, actor=hr_manager)

    assert (await container.facade.get_request(pending.id)).status is RequestStatus.PENDING_HITL
    assert await _held_permissions(container, "E003") == HOLDINGS["E003"]
    assert (await _audit_actions(container))[-1] == "EXECUTE_DENIED"


async def test_cannot_execute_straight_from_draft(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    draft = await container.facade.create_request(OFFBOARD_HUY, actor=hr_manager)

    with pytest.raises(InvalidStateTransitionError):
        await container.facade.approve_and_execute(draft.id, actor=it_admin)
    with pytest.raises(InvalidStateTransitionError):
        await container.facade.submit_request(draft.id, actor=hr_manager)

    assert await _held_permissions(container, "E003") == HOLDINGS["E003"]


async def test_critical_sod_conflict_blocks_execution_even_for_it_admin(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    pending = await _create_pending(container, PROMOTE_CHAU_WITH_HANDOVER, hr_manager)
    assert pending.dry_run is not None
    assert [v.rule_id for v in pending.dry_run.sod_violations] == ["SOD-001"]
    assert pending.dry_run.ai_explanation is not None
    assert pending.dry_run.ai_explanation.citations[0] == "sod-rules.md § SOD-001"

    with pytest.raises(SodConflictBlockedError, match="SOD-001"):
        await container.facade.approve_and_execute(pending.id, actor=it_admin)

    assert (await container.facade.get_request(pending.id)).status is RequestStatus.PENDING_HITL
    assert await _held_permissions(container, "E002") == HOLDINGS["E002"]
    assert (await _audit_actions(container))[-1] == "EXECUTE_FAILED"


async def test_rejected_request_cannot_be_executed_or_rolled_back(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    pending = await _create_pending(container, OFFBOARD_HUY, hr_manager)

    rejected = await container.facade.reject_request(pending.id, actor=it_admin)
    assert rejected.status is RequestStatus.REJECTED

    with pytest.raises(InvalidStateTransitionError):
        await container.facade.approve_and_execute(pending.id, actor=it_admin)
    with pytest.raises(InvalidStateTransitionError):
        await container.facade.rollback_request(pending.id, actor=it_admin)


async def test_create_request_validates_target_role_and_employee(
    container: ServiceContainer, hr_manager: Actor
) -> None:
    without_role = CreateRequestInput(type=RequestType.ONBOARDING, employee_id="E001")
    unknown_employee = CreateRequestInput(type=RequestType.OFFBOARDING, employee_id="E999")

    with pytest.raises(InvalidRequestError):
        await container.facade.create_request(without_role, actor=hr_manager)
    with pytest.raises(NotFoundError):
        await container.facade.create_request(unknown_employee, actor=hr_manager)


async def test_audit_log_is_hash_chained_and_detects_tampering(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    pending = await _create_pending(container, OFFBOARD_HUY, hr_manager)
    await container.facade.approve_and_execute(pending.id, actor=it_admin)
    entries = list(reversed((await container.audit_logs.list_page(EVERYTHING)).items))

    assert len(entries) == 5  # startup DRIFT_SCAN + create, dry-run, submit, execute
    assert is_audit_chain_intact(entries)
    assert entries[1].prev_hash == entries[0].hash

    tampered = [entries[0], entries[1].model_copy(update={"detail": "đã bị sửa"}), *entries[2:]]
    assert not is_audit_chain_intact(tampered)
    assert not is_audit_chain_intact([entries[0], *entries[2:]])
