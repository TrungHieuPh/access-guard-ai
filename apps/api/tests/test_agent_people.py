"""Several people in one message: who is meant, what changes for whom, and how open rows are completed."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import ServiceContainer, get_service_container
from app.core.enums import AgentOutcome, ClarificationCode, EmployeeStatus, RequestType, Role
from app.core.exceptions import InvalidRequestError, InvalidStateTransitionError, NotFoundError, PermissionDeniedError
from app.core.security import Actor
from app.main import app
from app.schemas.agent import (
    AgentRunItemSchema,
    AgentRunSchema,
    JobRoleOptionSchema,
    ResolveRunItemInput,
    UpdateAgentConfigurationInput,
)
from app.services.agent.mentions import clean_message, find_mentions, find_tags
from app.services.agent.person_tasks import PersonTask, split_by_person
from app.services.agent.planner import ChangeIntent
from app.services.agent.run_items import narrow_namesakes
from app.services.policy_catalog import get_seed_policy
from app.services.seed import EMPLOYEES, FINANCE_MANAGER, SOFTWARE_ENGINEER, TECH_LEAD
from tests.helpers import EVERYTHING, get_only_item

ROLES = [
    JobRoleOptionSchema(department=role.department, title=role.title, aliases=role.aliases)
    for role in get_seed_policy().role_baselines
]
NAMESAKES = [employee for employee in EMPLOYEES if employee.full_name == "Nguyễn Minh Quân"]


def _split(message: str) -> list[PersonTask]:
    text = clean_message(message)
    return split_by_person(text, find_mentions(text, EMPLOYEES, ROLES, find_tags(message)))


def _ids(task: PersonTask) -> list[str]:
    return [employee.id for employee in task.candidates]


def _summary(item: AgentRunItemSchema) -> tuple[str | None, RequestType | None, str | None]:
    return (
        item.employee.id if item.employee else None,
        item.request_type,
        item.to_role.title if item.to_role else None,
    )


# ---- who is meant -----------------------------------------------------------------
@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("An và Huy cùng nghỉ việc", [["E001"], ["E003"]]),
        ("Chuyển sang Tech Lead: E001, E003, E006", [["E001"], ["E003"], ["E006"]]),
        ("E001\nE003\r\nE006\nchuyển sang Tech Lead", [["E001"], ["E003"], ["E006"]]),
        ("Lê Minh Châu (E002) và Huy nghỉ việc", [["E002"], ["E003"]]),
        ("quan.nguyen3@acme.vn nghỉ việc", [["E008"]]),
        ("Hoang Gia Huy va Le Minh Chau nghi viec", [["E003"], ["E002"]]),
        ("Quân bên Finance nghỉ việc", [["E007"]]),
        ("Quân (Finance) và Quân (Sales) nghỉ việc", [["E007"], ["E008"]]),
        ("Trần Văn Bình và Châu nghỉ việc", [[], ["E002"]]),
        ("E999 và E003 nghỉ việc", [[], ["E003"]]),
        ("Cho nghỉ việc giúp tôi", []),
        # A tag always counts, also when nobody was picked from the list and the words ran together.
        ("Cho @quan nghỉ việc", [["E006", "E007", "E008", "E009", "E010"]]),
        ("Chuyển @le minh chaulên Finance Manager, cho @huynghỉ việc", [[], []]),
        ("Cho @minh chau và @E003 nghỉ việc", [["E002"], ["E003"]]),
        ("Cho @xyz Huy nghỉ việc", [[], ["E003"]]),
        ("huy.hoang@acme.vn nghỉ việc", [["E003"]]),
    ],
)
def test_everyone_written_gets_a_task(message: str, expected: list[list[str]]) -> None:
    assert [_ids(task) for task in _split(message)] == expected


def test_a_shared_name_keeps_all_its_candidates() -> None:
    [task] = _split("Nguyễn Minh Quân nghỉ việc")

    assert _ids(task) == [employee.id for employee in NAMESAKES]
    assert not task.is_identified


def test_name_and_id_of_different_people_contradict_each_other() -> None:
    [task] = _split("Lê Minh Châu (E003) nghỉ việc")

    assert task.is_contradictory and set(_ids(task)) == {"E002", "E003"}


@pytest.mark.parametrize(
    "message",
    [
        "Hoàng Gia Huy nghỉ việc, bàn giao cho Nguyễn Văn An",
        "Huy nghỉ việc, chuyển giao tài liệu cho An",
        "Huy nghỉ việc theo yêu cầu của An",
    ],
)
async def test_people_who_are_only_named_are_left_alone(
    container: ServiceContainer, hr_manager: Actor, message: str
) -> None:
    run = await container.agent.run(message, actor=hr_manager)

    assert [(item.outcome, _summary(item)[0]) for item in run.items] == [
        (AgentOutcome.DRAFT_CREATED, "E003"),
        (AgentOutcome.NO_CHANGE, "E001"),
    ]


@pytest.mark.parametrize(
    ("message", "row_count"),
    [
        ("Chuyển Nguyễn Minh Quân sang Tech Lead, cho @quan nghỉ việc", 2),
        ("Nguyễn Minh Quân lên Tech Lead. Nguyễn Minh Quân được giữ quyền cũ", 1),
        ("Nguyễn Minh Quân nghỉ việc, Nguyễn Minh Quân lên Tech Lead. Nguyễn Minh Quân được giữ quyền cũ", 2),
        ("Lê Minh Châu lên Finance Manager. Châu được giữ quyền cũ", 1),
    ],
)
def test_a_shared_name_with_two_changes_is_two_people(message: str, row_count: int) -> None:
    tasks = _split(message)

    assert len(tasks) == row_count
    assert tasks[-1].is_keeping_old_access is ("giữ quyền cũ" in message)


# ---- namesakes ----------------------------------------------------------------------
def test_namesakes_the_change_makes_no_sense_for_are_dropped() -> None:
    leaving = narrow_namesakes(NAMESAKES, ChangeIntent(RequestType.OFFBOARDING), ())
    moving = narrow_namesakes(NAMESAKES, ChangeIntent(RequestType.INTERNAL_TRANSFER, SOFTWARE_ENGINEER), ())

    assert [employee.id for employee in leaving] == ["E006", "E007", "E008", "E009"]
    assert [employee.id for employee in moving] == ["E007", "E008", "E009"]


def test_the_last_namesake_is_not_assumed_when_already_named() -> None:
    terminated = next(employee for employee in NAMESAKES if employee.status is EmployeeStatus.TERMINATED)
    pair = [NAMESAKES[0], terminated]
    leaving = ChangeIntent(RequestType.OFFBOARDING)

    assert narrow_namesakes(pair, leaving, ()) == [NAMESAKES[0]]
    assert narrow_namesakes(pair, leaving, {NAMESAKES[0].id}) == pair


# ---- runs ------------------------------------------------------------------------------
async def test_each_person_can_have_a_different_change(container: ServiceContainer, hr_manager: Actor) -> None:
    message = "Chuyển An sang Tech Lead, Châu lên Finance Manager, Huy nghỉ việc"

    run = await container.agent.run(message, actor=hr_manager)

    assert [_summary(item) for item in run.items] == [
        ("E001", RequestType.INTERNAL_TRANSFER, "Tech Lead"),
        ("E002", RequestType.INTERNAL_TRANSFER, "Finance Manager"),
        ("E003", RequestType.OFFBOARDING, None),
    ]
    assert len({item.request_id for item in run.items if item.request_id}) == 3
    assert (await container.facade.list_requests(EVERYTHING)).total == 3


async def test_one_open_row_does_not_stop_the_others(container: ServiceContainer, hr_manager: Actor) -> None:
    run = await container.agent.run("Trần Văn Bình, Quân và Huy nghỉ việc", actor=hr_manager)

    codes = [item.clarification.code if item.clarification else None for item in run.items]
    assert codes == [ClarificationCode.EMPLOYEE_NOT_FOUND, ClarificationCode.EMPLOYEE_AMBIGUOUS, None]
    assert run.items[2].outcome is AgentOutcome.DRAFT_CREATED


async def test_a_negated_person_is_not_changed_with_the_others(container: ServiceContainer, hr_manager: Actor) -> None:
    run = await container.agent.run("Phạm Thu Hà không nghỉ việc, chỉ Huy nghỉ việc", actor=hr_manager)

    assert [item.outcome for item in run.items] == [AgentOutcome.NEEDS_CLARIFICATION, AgentOutcome.DRAFT_CREATED]


async def test_too_many_people_are_refused_as_a_whole(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    configuration = (await container.agent.get_overview()).configuration
    changes = configuration.model_dump(exclude={"updated_by", "updated_at"}) | {"max_people_per_run": 2}
    await container.agent.update_configuration(
        changes=UpdateAgentConfigurationInput.model_validate(changes), actor=it_admin
    )

    run = await container.agent.run("E001, E002, E003 nghỉ việc", actor=hr_manager)

    assert run.items == []
    assert run.clarification is not None
    assert (run.clarification.code, run.clarification.limit) == (ClarificationCode.TOO_MANY_PEOPLE, 2)
    assert (await container.facade.list_requests(EVERYTHING)).total == 0


# ---- completing a row ---------------------------------------------------------------------
async def _run_namesake(container: ServiceContainer, actor: Actor) -> AgentRunSchema:
    return await container.agent.run("Quân và Huy nghỉ việc", actor=actor)


async def test_picking_the_person_completes_the_row(container: ServiceContainer, hr_manager: Actor) -> None:
    run = await _run_namesake(container, hr_manager)

    updated = await container.agent.resolve_item(run.id, 1, ResolveRunItemInput(employee_id="E008"), actor=hr_manager)

    first, second = updated.items
    assert (first.outcome, _summary(first)) == (
        AgentOutcome.DRAFT_CREATED,
        ("E008", RequestType.OFFBOARDING, None),
    )
    assert second == run.items[1]
    assert (await container.agent.list_runs(EVERYTHING, actor=hr_manager)).items == [updated]
    entry = (await container.audit_logs.list_page(EVERYTHING)).items[0]
    assert (entry.action, entry.request_id) == ("RESOLVE_AGENT_ITEM", first.request_id)


async def test_a_row_can_be_completed_step_by_step(container: ServiceContainer, hr_manager: Actor) -> None:
    run = await container.agent.run("Cho tôi xem quyền của Châu", actor=hr_manager)
    transfer = ResolveRunItemInput(request_type=RequestType.INTERNAL_TRANSFER)

    asked = get_only_item(await container.agent.resolve_item(run.id, 1, transfer, actor=hr_manager))
    assert asked.clarification is not None and asked.clarification.code is ClarificationCode.ROLE_UNCLEAR

    role = ResolveRunItemInput(to_role=FINANCE_MANAGER)
    done = get_only_item(await container.agent.resolve_item(run.id, 1, role, actor=hr_manager))
    assert _summary(done) == ("E002", RequestType.INTERNAL_TRANSFER, "Finance Manager")
    assert done.outcome is AgentOutcome.DRAFT_CREATED


async def test_an_answer_gets_the_same_checks(container: ServiceContainer, hr_manager: Actor) -> None:
    run = await container.agent.run("Chuyển Quân sang Tech Lead", actor=hr_manager)
    terminated = ResolveRunItemInput(employee_id="E010")

    item = get_only_item(await container.agent.resolve_item(run.id, 1, terminated, actor=hr_manager))

    assert item.to_role == TECH_LEAD
    assert item.clarification is not None and item.clarification.code is ClarificationCode.EMPLOYEE_TERMINATED


async def test_refused_answers(container: ServiceContainer, hr_manager: Actor, it_admin: Actor) -> None:
    run = await _run_namesake(container, it_admin)
    answer = ResolveRunItemInput(employee_id="E008")

    with pytest.raises(PermissionDeniedError):
        await container.agent.resolve_item(run.id, 1, answer, actor=hr_manager)
    with pytest.raises(InvalidRequestError):  # Huy already has the second row
        await container.agent.resolve_item(run.id, 1, ResolveRunItemInput(employee_id="E003"), actor=it_admin)
    with pytest.raises(InvalidStateTransitionError):
        await container.agent.resolve_item(run.id, 2, answer, actor=it_admin)
    with pytest.raises(NotFoundError):
        await container.agent.resolve_item(run.id, 9, answer, actor=it_admin)
    with pytest.raises(NotFoundError):
        await container.agent.resolve_item("RUN-9999", 1, answer, actor=it_admin)


# ---- HTTP -------------------------------------------------------------------------------------
@pytest.fixture
def client(container: ServiceContainer) -> Iterator[TestClient]:
    app.dependency_overrides[get_service_container] = lambda: container
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_resolve_and_submit_over_http(client: TestClient) -> None:
    token = client.post("/auth/login", json={"role": Role.HR_MANAGER}).json()["token"]
    client.headers["Authorization"] = f"Bearer {token}"
    run = client.post("/agent/runs", json={"message": "Quân và Huy nghỉ việc"}).json()

    resolved = client.post(f"/agent/runs/{run['id']}/items/1/resolve", json={"employee_id": "E008"})
    assert resolved.status_code == 200
    request_ids = [item["request_id"] for item in resolved.json()["items"]]

    submitted = client.post("/requests/batch/submit", json={"request_ids": request_ids})
    assert submitted.status_code == 200
    assert [result["is_successful"] for result in submitted.json()] == [True, True]
    assert client.post("/requests/batch/approve", json={"request_ids": request_ids}).status_code == 403
    assert client.post("/requests/batch/submit", json={"request_ids": []}).status_code == 422
