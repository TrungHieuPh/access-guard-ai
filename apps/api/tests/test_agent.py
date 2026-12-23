from collections.abc import Iterator, Mapping, Sequence

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

from app.api.deps import ServiceContainer, get_service_container
from app.core.enums import (
    AgentEngine,
    AgentOutcome,
    AgentToolName,
    ClarificationCode,
    RequestStatus,
    RequestType,
    Role,
)
from app.core.exceptions import AgentDisabledError, InvalidRequestError, NotFoundError, PermissionDeniedError
from app.core.security import Actor
from app.main import app
from app.schemas.agent import AgentConfigurationSchema, UpdateAgentConfigurationInput
from app.schemas.request import CreateRequestInput
from app.services.agent.llm_planner import LlmPlanner, build_tool_schemas
from app.services.agent.planner import AgentPlan, ChangeIntent, RuleBasedPlanner
from app.services.agent.service import AgentService, build_default_configuration
from app.services.agent.text_matching import detect_request_types, is_asking_to_keep_old_access, match_employees
from app.services.agent.toolbox import REQUIRED_TOOLS, AgentToolbox
from app.services.policy_catalog import get_seed_policy
from app.services.repositories.in_memory import InMemoryAgentConfigurationRepository, InMemoryAgentRunRepository
from app.services.seed import FINANCE_MANAGER, HOLDINGS
from tests.helpers import EVERYTHING, SeedPolicySource, get_only_item

PROMOTE_WITH_OLD_ACCESS = "Chuyển Lê Minh Châu lên Finance Manager, giữ quyền cũ để bàn giao"


def _changed(configuration: AgentConfigurationSchema, **changes: object) -> UpdateAgentConfigurationInput:
    current = configuration.model_dump(exclude={"updated_by", "updated_at"})
    return UpdateAgentConfigurationInput(**{**current, **changes})


async def _configure(container: ServiceContainer, actor: Actor, **changes: object) -> None:
    overview = await container.agent.get_overview()
    await container.agent.update_configuration(changes=_changed(overview.configuration, **changes), actor=actor)


async def _last_audit_action(container: ServiceContainer) -> str:
    return (await container.audit_logs.list_page(EVERYTHING)).items[0].action


# ---- text rules ----------------------------------------------------------------
@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("Hoàng Gia Huy nghỉ việc từ thứ Sáu", [RequestType.OFFBOARDING]),
        ("Huy nghỉ việc, chuyển giao tài liệu cho An", [RequestType.OFFBOARDING]),
        ("Nhân viên mới An vào làm Software Engineer", [RequestType.ONBOARDING]),
        ("Chuyển Châu sang Finance Manager", [RequestType.INTERNAL_TRANSFER]),
        ("Promote Châu to Finance Manager", [RequestType.INTERNAL_TRANSFER]),
        ("Cho tôi xem quyền của Châu", []),
        ("Onboarding An rồi offboarding Huy", [RequestType.OFFBOARDING, RequestType.ONBOARDING]),
    ],
)
def test_request_type_detection(message: str, expected: list[RequestType]) -> None:
    assert detect_request_types(message) == expected


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("giữ lại quyền cũ 30 ngày", True),
        ("keep the old access", True),
        ("không giữ quyền cũ", False),
        ("không cần giữ quyền cũ", False),
        ("đã bàn giao xong", False),
    ],
)
def test_keep_old_access_detection(message: str, expected: bool) -> None:
    assert is_asking_to_keep_old_access(message) is expected


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("E003 nghỉ việc", ["E003"]),
        ("le minh chau len finance manager", ["E002"]),
        ("minh châu", ["E002"]),
        ("Cho Huy nghỉ việc", ["E003"]),
        ("an toàn thông tin", []),
        ("An và Châu", ["E001", "E002"]),
    ],
)
async def test_employee_matching(container: ServiceContainer, query: str, expected: list[str]) -> None:
    employees = await container.directory.list_employees()

    assert [employee.id for employee in match_employees(query, employees)] == expected


# ---- runs without an LLM ----------------------------------------------------------
async def test_offboarding_message_becomes_a_draft_and_nothing_more(
    container: ServiceContainer, hr_manager: Actor
) -> None:
    run = await container.agent.run("Hoàng Gia Huy nghỉ việc từ thứ Sáu", actor=hr_manager)

    item = get_only_item(run)
    assert (item.outcome, run.engine) == (AgentOutcome.DRAFT_CREATED, AgentEngine.RULE_BASED)
    assert item.request_id is not None and item.simulation is not None
    draft = await container.facade.get_request(item.request_id)
    assert (draft.status, draft.employee.id, draft.dry_run) == (RequestStatus.DRAFT, "E003", None)
    assert await container.facade.list_current_permissions("E003") == HOLDINGS["E003"]
    assert [step.tool for step in run.steps] == [AgentToolName.FIND_EMPLOYEE, AgentToolName.SIMULATE_CHANGE]
    assert await _last_audit_action(container) == "RUN_AGENT"


async def test_critical_conflict_is_avoided_and_the_alternative_is_proved_clean(
    container: ServiceContainer, hr_manager: Actor
) -> None:
    run = await container.agent.run(PROMOTE_WITH_OLD_ACCESS, actor=hr_manager)

    item = get_only_item(run)
    assert (item.outcome, item.avoided_rule_ids) == (AgentOutcome.DRAFT_CREATED, ["SOD-001"])
    assert item.to_role == FINANCE_MANAGER and not item.handover_keep_old_access
    assert item.simulation is not None and item.simulation.sod_violations == []
    draft = await container.facade.get_request(item.request_id or "")
    assert not draft.handover_keep_old_access
    assert draft.reason is not None and "đã bỏ phần giữ quyền cũ để tránh SOD-001" in draft.reason
    assert [step.tool for step in run.steps].count(AgentToolName.SIMULATE_CHANGE) == 2


@pytest.mark.parametrize(
    ("message", "code"),
    [
        ("Cho tôi xem quyền của Châu", ClarificationCode.REQUEST_TYPE_UNCLEAR),
        ("Đừng cho Huy nghỉ việc", ClarificationCode.REQUEST_TYPE_UNCLEAR),
        ("Hủy yêu cầu nghỉ việc của Huy", ClarificationCode.REQUEST_TYPE_UNCLEAR),
        ("Không chuyển Huy sang Tech Lead", ClarificationCode.REQUEST_TYPE_UNCLEAR),
        ("Trần Văn Bình nghỉ việc", ClarificationCode.EMPLOYEE_NOT_FOUND),
        ("Chuyển Võ Thanh Tùng sang Software Engineer", ClarificationCode.EMPLOYEE_TERMINATED),
    ],
)
async def test_unclear_messages_ask_instead_of_guessing(
    container: ServiceContainer, hr_manager: Actor, message: str, code: ClarificationCode
) -> None:
    item = get_only_item(await container.agent.run(message, actor=hr_manager))

    assert item.outcome is AgentOutcome.NEEDS_CLARIFICATION
    assert item.clarification is not None and item.clarification.code is code
    assert (await container.facade.list_requests(EVERYTHING)).total == 0


async def test_transfer_without_a_role_lists_the_choices(container: ServiceContainer, hr_manager: Actor) -> None:
    item = get_only_item(await container.agent.run("Thăng chức cho Châu", actor=hr_manager))

    assert item.clarification is not None and item.clarification.code is ClarificationCode.ROLE_UNCLEAR
    assert FINANCE_MANAGER in item.clarification.role_options


async def test_message_without_anyone_asks_about_the_whole_message(
    container: ServiceContainer, hr_manager: Actor
) -> None:
    run = await container.agent.run("Cho nghỉ việc giúp tôi", actor=hr_manager)

    assert run.items == []
    assert run.clarification is not None and run.clarification.code is ClarificationCode.EMPLOYEE_NOT_FOUND


# ---- LLM planner (scripted model, no network) ------------------------------------------
class ScriptedModel:
    """Replays tool calls and remembers what it was shown."""

    def __init__(self, *turns: Sequence[tuple[str, Mapping[str, object]]]) -> None:
        self._turns = list(turns)
        self.seen: list[BaseMessage] = []

    async def ainvoke(self, messages: list[BaseMessage]) -> BaseMessage:
        self.seen = messages
        turn = self._turns.pop(0) if len(self._turns) > 1 else self._turns[0]
        calls = [{"name": name, "args": dict(args), "id": f"call-{i}"} for i, (name, args) in enumerate(turn)]
        return AIMessage("", tool_calls=calls)


def _toolbox(container: ServiceContainer) -> AgentToolbox:
    return AgentToolbox(container.directory, SeedPolicySource(), container.facade, list(AgentToolName))


async def _plan(model: ScriptedModel, message: str, toolbox: AgentToolbox, *, max_tool_calls: int = 10) -> AgentPlan:
    tasks = await toolbox.split_by_person(message)
    return await LlmPlanner(lambda _: model, max_tool_calls, RuleBasedPlanner()).plan(message, tasks, toolbox)


async def test_llm_investigates_then_proposes(container: ServiceContainer) -> None:
    model = ScriptedModel(
        [("find_employee", {"query": "Huy"})],
        [("propose_change", {"type": "OFFBOARDING", "employee_id": "E003", "rationale": "Huy nghỉ việc"})],
    )
    toolbox = _toolbox(container)

    plan = await _plan(model, "cho Huy nghỉ", toolbox)

    assert (plan.engine, plan.is_fallback, len(plan.people)) == (AgentEngine.LLM, False, 1)
    assert plan.people[0].task.candidates[0].id == "E003"
    assert plan.people[0].intent == ChangeIntent(RequestType.OFFBOARDING, rationale="Huy nghỉ việc")
    assert [step.tool for step in toolbox.steps] == [AgentToolName.FIND_EMPLOYEE] * 2


async def test_llm_must_look_data_up_before_asking(container: ServiceContainer) -> None:
    model = ScriptedModel(
        [("ask_user", {"question": "Ai?"})],
        [("find_employee", {"query": "bình"})],
        [("ask_user", {"question": "Không thấy ai tên bình, bạn cho tôi mã nhân viên?"})],
    )
    toolbox = _toolbox(container)

    plan = await _plan(model, "bình mới vào", toolbox)

    assert plan.clarification is not None and plan.clarification.question is not None
    assert plan.clarification.question.startswith("Không thấy ai")
    assert toolbox.steps[-1].arguments == {"query": "bình"}


async def test_rationale_is_dropped_when_the_proposal_was_changed(
    container: ServiceContainer, hr_manager: Actor
) -> None:
    proposal = {
        "type": "INTERNAL_TRANSFER",
        "employee_id": "E002",
        "to_role": FINANCE_MANAGER.model_dump(),
        "handover_keep_old_access": True,
        "rationale": "Giữ quyền cũ 30 ngày",
    }
    model = ScriptedModel([("find_employee", {"query": "Châu"})], [("propose_change", proposal)])
    agent = AgentService(
        directory=container.directory,
        policy_source=SeedPolicySource(),
        access=container.facade,
        configurations=InMemoryAgentConfigurationRepository(build_default_configuration("scripted")),
        runs=InMemoryAgentRunRepository(),
        event_publisher=container.agent.event_publisher,
        llm_planner_factory=lambda _, limit, fallback: LlmPlanner(lambda _: model, limit, fallback),
        allowed_models=["scripted"],
    )

    run = await agent.run(PROMOTE_WITH_OLD_ACCESS, actor=hr_manager)

    item = get_only_item(run)
    assert (run.engine, item.avoided_rule_ids, item.rationale) == (AgentEngine.LLM, ["SOD-001"], None)


@pytest.mark.parametrize(
    ("message", "is_kept"),
    [("Chuyển Huy sang làm kỹ sư kiểm thử", False), ("Chuyển Huy sang làm kỹ sư kiểm thử, giữ quyền cũ", True)],
)
async def test_llm_cannot_keep_old_access_on_its_own(container: ServiceContainer, message: str, is_kept: bool) -> None:
    proposal = {
        "type": "INTERNAL_TRANSFER",
        "employee_id": "E003",
        "to_role": {"department": "Engineering", "title": "QA Engineer"},
        "handover_keep_old_access": True,
        "rationale": "Giữ quyền cũ để bàn giao",
    }
    model = ScriptedModel([("propose_change", proposal)])

    intent = (await _plan(model, message, _toolbox(container))).people[0].intent

    assert intent.is_keeping_old_access is is_kept
    assert (intent.rationale is not None) is is_kept


async def test_wrong_department_error_names_the_right_one(container: ServiceContainer) -> None:
    with pytest.raises(NotFoundError, match="Finance"):
        await _toolbox(container).call(
            AgentToolName.GET_ROLE_BASELINE, {"department": "HR", "title": "Payroll Specialist"}
        )


async def test_llm_calling_an_unknown_tool_gets_an_error_and_changes_nothing(container: ServiceContainer) -> None:
    model = ScriptedModel(
        [("approve_and_execute", {"request_id": "REQ-1"})],
        [("ask_user", {"question": "Bạn muốn làm gì?"})],
    )

    plan = await _plan(model, "duyệt giúp tôi", _toolbox(container))

    assert plan.clarification is not None and plan.clarification.question == "Bạn muốn làm gì?"
    errors = [message for message in model.seen if isinstance(message, ToolMessage)]
    assert len(errors) == 1 and "error" in str(errors[0].content)


async def test_llm_that_never_finishes_falls_back_to_the_rules(container: ServiceContainer) -> None:
    model = ScriptedModel([("list_job_roles", {})])
    toolbox = _toolbox(container)

    plan = await _plan(model, "Huy nghỉ việc", toolbox, max_tool_calls=4)

    assert (plan.engine, plan.is_fallback) == (AgentEngine.RULE_BASED, True)
    assert plan.people[0].intent.request_type is RequestType.OFFBOARDING
    assert [step.tool for step in toolbox.steps].count(AgentToolName.LIST_JOB_ROLES) == 4


TWO_LEAVERS = "Huy nghỉ việc, Châu lên Finance Manager"


async def test_a_person_the_llm_forgets_is_read_by_the_rules(container: ServiceContainer) -> None:
    answer = ("propose_change", {"type": "OFFBOARDING", "employee_id": "E003", "rationale": "Huy nghỉ"})
    model = ScriptedModel([answer], [("list_job_roles", {})])

    plan = await _plan(model, TWO_LEAVERS, _toolbox(container), max_tool_calls=4)

    assert plan.engine is AgentEngine.LLM
    assert [person.intent.request_type for person in plan.people] == [
        RequestType.OFFBOARDING,
        RequestType.INTERNAL_TRANSFER,
    ]
    assert plan.people[1].intent.to_role == FINANCE_MANAGER
    assert "Lê Minh Châu" in str([message.content for message in model.seen if isinstance(message, ToolMessage)])


async def test_llm_cannot_add_people_the_message_does_not_name(container: ServiceContainer) -> None:
    proposals = [
        ("propose_change", {"type": "OFFBOARDING", "employee_id": employee_id, "rationale": "nghỉ"})
        for employee_id in ("E003", "E005")
    ]

    plan = await _plan(ScriptedModel(proposals), "Huy nghỉ việc", _toolbox(container))

    assert [person.task.candidates[0].id for person in plan.people] == ["E003"]


async def test_llm_cannot_turn_a_refusal_into_a_change(container: ServiceContainer) -> None:
    proposal = ("propose_change", {"type": "OFFBOARDING", "employee_id": "E003", "rationale": "nghỉ"})

    plan = await _plan(ScriptedModel([proposal]), "Đừng cho Huy nghỉ việc", _toolbox(container))

    assert plan.people[0].intent.request_type is None


async def test_llm_question_does_not_undo_what_the_message_says(container: ServiceContainer) -> None:
    model = ScriptedModel(
        [
            ("propose_change", {"type": "OFFBOARDING", "employee_id": "E003", "rationale": "nghỉ"}),
            ("ask_user", {"question": "Cho xin mã nhân viên của Châu?", "employee_id": "E002"}),
        ]
    )

    leaver, promoted = (await _plan(model, TWO_LEAVERS, _toolbox(container))).people

    assert leaver.intent.request_type is RequestType.OFFBOARDING
    assert promoted.intent.request_type is RequestType.INTERNAL_TRANSFER
    assert promoted.intent.to_role == FINANCE_MANAGER


@pytest.mark.parametrize("answered_as", ["E006", "Nguyễn Minh Quân"])
async def test_one_llm_answer_is_not_used_for_two_people_of_the_same_name(
    container: ServiceContainer, answered_as: str
) -> None:
    proposal = ("propose_change", {"type": "OFFBOARDING", "employee_id": answered_as, "rationale": "nghỉ"})
    message = "Nguyễn Minh Quân sang Tech Lead, Nguyễn Minh Quân nghỉ việc"

    plan = await _plan(ScriptedModel([proposal]), message, _toolbox(container))

    assert [person.intent.request_type for person in plan.people] == [
        RequestType.INTERNAL_TRANSFER,
        RequestType.OFFBOARDING,
    ]


async def test_llm_answer_with_an_id_is_for_the_identified_namesake_only(container: ServiceContainer) -> None:
    proposal = ("propose_change", {"type": "OFFBOARDING", "employee_id": "E006", "rationale": "nghỉ"})
    message = "E006 nghỉ việc, Nguyễn Minh Quân sang Tech Lead"

    identified, still_open = (await _plan(ScriptedModel([proposal]), message, _toolbox(container))).people

    assert identified.intent.request_type is RequestType.OFFBOARDING
    assert still_open.intent.request_type is RequestType.INTERNAL_TRANSFER


async def test_tool_schemas_follow_the_enabled_tools(container: ServiceContainer) -> None:
    toolbox = AgentToolbox(container.directory, SeedPolicySource(), container.facade, [AgentToolName.READ_POLICY])

    names = {schema["function"]["name"] for schema in build_tool_schemas(toolbox)}

    assert names == {*REQUIRED_TOOLS, "read_policy", "propose_change", "ask_user"}


async def test_steps_keep_structured_results_for_the_screen(container: ServiceContainer) -> None:
    toolbox = _toolbox(container)

    await toolbox.call(AgentToolName.FIND_EMPLOYEE, {"query": "Châu"})
    await toolbox.simulate(CreateRequestInput(type=RequestType.OFFBOARDING, employee_id="E003"))
    with pytest.raises(NotFoundError):
        await toolbox.call(AgentToolName.GET_EMPLOYEE_ACCESS, {"employee_id": "E999"})

    found, simulated, failed = toolbox.steps
    assert found.output == [
        {
            "id": "E002",
            "full_name": "Lê Minh Châu",
            "department": "Finance",
            "title": "Accountant",
            "status": "ACTIVE",
        }
    ]
    assert isinstance(simulated.output, dict)
    diff = simulated.output["diff"]
    assert isinstance(diff, list) and len(diff) == len(HOLDINGS["E003"])
    assert not failed.is_successful and isinstance(failed.output, str) and "E999" in failed.output


async def test_every_optional_tool_answers(container: ServiceContainer) -> None:
    toolbox = _toolbox(container)

    access = await toolbox.call(AgentToolName.GET_EMPLOYEE_ACCESS, {"employee_id": "E003"})
    baseline = await toolbox.call(AgentToolName.GET_ROLE_BASELINE, FINANCE_MANAGER.model_dump())
    policy = await toolbox.call(AgentToolName.READ_POLICY, {"document": "sod-rules.md"})

    assert frozenset(access.permissions) == HOLDINGS["E003"]
    assert len(baseline) == 7
    assert "SOD-001" in policy


# ---- management ----------------------------------------------------------------------
async def test_disabled_agent_refuses_to_run(container: ServiceContainer, hr_manager: Actor, it_admin: Actor) -> None:
    await _configure(container, it_admin, is_enabled=False)

    with pytest.raises(AgentDisabledError):
        await container.agent.run("Huy nghỉ việc", actor=hr_manager)


async def test_without_draft_permission_the_agent_only_proposes(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    await _configure(container, it_admin, can_create_drafts=False)

    run = await container.agent.run("Huy nghỉ việc", actor=hr_manager)

    item = get_only_item(run)
    assert (item.outcome, item.request_id) == (AgentOutcome.PROPOSED, None)
    assert (await container.facade.list_requests(EVERYTHING)).total == 0


async def test_only_it_admin_changes_the_configuration_and_both_attempts_are_audited(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    with pytest.raises(PermissionDeniedError):
        await _configure(container, hr_manager, is_enabled=False)
    assert await _last_audit_action(container) == "UPDATE_AGENT_DENIED"
    assert (await container.agent.get_overview()).configuration.is_enabled

    await _configure(container, it_admin, enabled_tools=list(REQUIRED_TOOLS))
    entry = (await container.audit_logs.list_page(EVERYTHING)).items[0]
    assert (entry.action, entry.request_id) == ("UPDATE_AGENT", None)
    assert "read_policy" in entry.detail


@pytest.mark.parametrize("changes", [{"enabled_tools": []}, {"model": "model-la"}])
async def test_unsafe_configurations_are_refused(
    container: ServiceContainer, it_admin: Actor, changes: dict[str, object]
) -> None:
    with pytest.raises(InvalidRequestError):
        await _configure(container, it_admin, **changes)


async def test_people_see_their_own_runs_and_it_admin_sees_all(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    await container.agent.run("Huy nghỉ việc", actor=hr_manager)
    await container.agent.run("Châu nghỉ việc", actor=it_admin)

    own = await container.agent.list_runs(EVERYTHING, actor=hr_manager)
    every = await container.agent.list_runs(EVERYTHING, actor=it_admin)
    assert ([run.id for run in own.items], own.total) == (["RUN-0001"], 1)
    assert [run.id for run in every.items] == ["RUN-0002", "RUN-0001"]


# ---- HTTP -------------------------------------------------------------------------------
@pytest.fixture
def client(container: ServiceContainer) -> Iterator[TestClient]:
    app.dependency_overrides[get_service_container] = lambda: container
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _headers(client: TestClient, role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/auth/login', json={'role': role}).json()['token']}"}


def test_agent_over_http(client: TestClient) -> None:
    assert client.get("/agent").status_code in (401, 403)
    hr_headers, admin_headers = _headers(client, Role.HR_MANAGER), _headers(client, Role.IT_ADMIN)

    overview = client.get("/agent", headers=hr_headers).json()
    assert overview["forbidden_actions"] == ["SUBMIT_FOR_APPROVAL", "EXECUTE", "REJECT", "ROLLBACK"]
    assert len(client.get("/policy", headers=hr_headers).json()["active"]["policy"]["sod_rules"]) == len(
        get_seed_policy().sod_rules
    )

    assert client.post("/agent/runs", headers=hr_headers, json={"message": "  "}).status_code == 422
    run = client.post("/agent/runs", headers=hr_headers, json={"message": PROMOTE_WITH_OLD_ACCESS})
    assert run.status_code == 201 and run.json()["items"][0]["outcome"] == "DRAFT_CREATED"
    assert client.get("/agent/runs", headers=hr_headers).json()["items"][0]["id"] == run.json()["id"]
    assert client.get("/agent/runs?limit=1000", headers=hr_headers).status_code == 422

    disabled = {**overview["configuration"], "is_enabled": False}
    assert client.put("/agent/configuration", headers=hr_headers, json=disabled).status_code == 403
    assert client.put("/agent/configuration", headers=admin_headers, json=disabled).status_code == 200
    assert client.post("/agent/runs", headers=hr_headers, json={"message": "Huy nghỉ việc"}).status_code == 409
