"""Runs the agent and manages it (switches, model, tools, history).

People are read from the message by fixed rules, the planner says what to change, run_items.py checks each person.
"""

from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from time import perf_counter

from app.core.decorators import audited_admin_action
from app.core.enums import (
    AgentEngine,
    AgentOutcome,
    AgentToolName,
    AuditAction,
    AuditOutcome,
    ClarificationCode,
)
from app.core.exceptions import (
    AgentDisabledError,
    InvalidRequestError,
    InvalidStateTransitionError,
    NotFoundError,
    PermissionDeniedError,
)
from app.core.security import Actor
from app.schemas.agent import (
    DEFAULT_PEOPLE_PER_RUN,
    DEFAULT_TOOL_CALLS,
    AgentConfigurationSchema,
    AgentOverviewSchema,
    AgentRunItemSchema,
    AgentRunSchema,
    AgentToolSchema,
    ClarificationSchema,
    ResolveRunItemInput,
    UpdateAgentConfigurationInput,
)
from app.schemas.page import Page, PageQuery
from app.schemas.request import EmployeeSchema
from app.services.agent.llm_planner import LlmPlannerFactory
from app.services.agent.planner import AgentPlan, AgentPlanner, RuleBasedPlanner
from app.services.agent.run_items import AgentAccessGateway, RunItemBuilder, answer_item
from app.services.agent.toolbox import REQUIRED_TOOLS, AgentToolbox
from app.services.events.publisher import AuditEventPublisher, DomainEvent, EventType
from app.services.policy.search import PolicySearch
from app.services.repositories import (
    ActivePolicySource,
    AgentConfigurationRepository,
    AgentRunRepository,
    DirectoryReader,
)

# Shown on the management page: what stays with people whatever the configuration says.
FORBIDDEN_ACTIONS = (
    AuditAction.SUBMIT_FOR_APPROVAL,
    AuditAction.EXECUTE,
    AuditAction.REJECT,
    AuditAction.ROLLBACK,
)


def _describe_run(run: AgentRunSchema) -> str:
    counts = Counter(item.outcome for item in run.items)
    outcomes = [f"{outcome} {count}" for outcome, count in counts.items()]
    if run.clarification:
        outcomes.append(run.clarification.code)
    return f"{run.id}: {len(run.items)} người; {', '.join(outcomes)}; {len(run.steps)} bước chỉ đọc; {run.engine}"


def build_default_configuration(model: str) -> AgentConfigurationSchema:
    return AgentConfigurationSchema(
        is_enabled=True,
        can_create_drafts=True,
        model=model,
        max_tool_calls=DEFAULT_TOOL_CALLS,
        max_people_per_run=DEFAULT_PEOPLE_PER_RUN,
        enabled_tools=list(AgentToolName),
    )


def _describe_configuration(configuration: AgentConfigurationSchema) -> str:
    disabled_tools = [tool for tool in AgentToolName if tool not in configuration.enabled_tools]
    return (
        f"Agent {'bật' if configuration.is_enabled else 'tắt'}; "
        f"tạo nháp: {'có' if configuration.can_create_drafts else 'không'}; model {configuration.model}; "
        f"tối đa {configuration.max_tool_calls} lượt gọi, {configuration.max_people_per_run} người mỗi đợt; "
        f"công cụ tắt: {', '.join(disabled_tools) or 'không'}"
    )


class AgentService:
    def __init__(
        self,
        directory: DirectoryReader,
        policy_source: ActivePolicySource,
        access: AgentAccessGateway,
        configurations: AgentConfigurationRepository,
        runs: AgentRunRepository,
        event_publisher: AuditEventPublisher,
        llm_planner_factory: LlmPlannerFactory | None,
        allowed_models: Sequence[str],
        policy_search: PolicySearch | None = None,
    ) -> None:
        self.event_publisher = event_publisher
        self._policy_search = policy_search
        self._directory = directory
        self._policy_source = policy_source
        self._access = access
        self._configurations = configurations
        self._runs = runs
        self._llm_planner_factory = llm_planner_factory
        self._allowed_models = tuple(dict.fromkeys(allowed_models))

    # ---- management ------------------------------------------------------------
    async def get_overview(self) -> AgentOverviewSchema:
        return AgentOverviewSchema(
            configuration=await self._configurations.get(),
            engine=AgentEngine.LLM if self._llm_planner_factory else AgentEngine.RULE_BASED,
            available_models=list(self._allowed_models),
            tools=[AgentToolSchema(name=name, is_required=name in REQUIRED_TOOLS) for name in AgentToolName],
            forbidden_actions=list(FORBIDDEN_ACTIONS),
        )

    @audited_admin_action(AuditAction.UPDATE_AGENT, _describe_configuration)
    async def update_configuration(
        self, *, changes: UpdateAgentConfigurationInput, actor: Actor
    ) -> AgentConfigurationSchema:
        if changes.model not in self._allowed_models:
            raise InvalidRequestError(f"Model {changes.model} không nằm trong danh sách cho phép.")
        if missing := REQUIRED_TOOLS - set(changes.enabled_tools):
            raise InvalidRequestError(f"Không thể tắt công cụ bắt buộc: {', '.join(sorted(missing))}.")
        configuration = AgentConfigurationSchema(
            **changes.model_dump(), updated_by=actor.name, updated_at=datetime.now(UTC)
        )
        await self._configurations.save(configuration)
        return configuration

    async def list_runs(self, query: PageQuery, *, actor: Actor) -> Page[AgentRunSchema]:
        """IT_ADMIN oversees every run; everyone else sees their own."""
        return await self._runs.list_page(query, actor_id=None if actor.is_it_admin else actor.user_id)

    # ---- running -----------------------------------------------------------------
    async def run(self, message: str, *, actor: Actor) -> AgentRunSchema:
        configuration = await self._get_enabled_configuration()
        started_at = perf_counter()
        toolbox = self._create_toolbox(configuration)
        plan = await self._plan(message, toolbox, configuration)
        items = await self._create_item_builder(toolbox, configuration, actor).build_all(plan.people)
        run = AgentRunSchema(
            id=await self._runs.next_run_id(),
            message=message,
            engine=plan.engine,
            is_fallback=plan.is_fallback,
            steps=toolbox.steps,
            items=items,
            clarification=plan.clarification,
            created_by=actor.name,
            created_by_id=actor.user_id,
            created_at=datetime.now(UTC),
            elapsed_ms=round((perf_counter() - started_at) * 1000),
        )
        await self._runs.save(run)
        await self._audit(AuditAction.RUN_AGENT, items, _describe_run(run), actor)
        return run

    async def resolve_item(
        self, run_id: str, position: int, answer: ResolveRunItemInput, *, actor: Actor
    ) -> AgentRunSchema:
        """The user completes one row. It gets the same checks as a fresh one; the other rows are left alone."""
        configuration = await self._get_enabled_configuration()
        run, item = await self._find_open_item(run_id, position, actor)
        person = answer_item(item, answer, await self._find_chosen_employee(run, item, answer))
        toolbox = self._create_toolbox(configuration)
        resolved = await self._create_item_builder(toolbox, configuration, actor).build(position, person)
        items = [resolved if other.position == position else other for other in run.items]
        updated = run.model_copy(update={"items": items, "steps": [*run.steps, *toolbox.steps]})
        await self._runs.save(updated)
        detail = f"{run.id}, dòng {position}: {resolved.outcome}"
        await self._audit(AuditAction.RESOLVE_AGENT_ITEM, [resolved], detail, actor)
        return updated

    async def _get_enabled_configuration(self) -> AgentConfigurationSchema:
        configuration = await self._configurations.get()
        if not configuration.is_enabled:
            raise AgentDisabledError("Agent đang tắt. Hãy tạo yêu cầu bằng form hoặc liên hệ IT Admin.")
        return configuration

    async def _plan(self, message: str, toolbox: AgentToolbox, configuration: AgentConfigurationSchema) -> AgentPlan:
        """Who is meant comes first and never from the LLM; too many people are refused before it is even called."""
        tasks = await toolbox.split_by_person(message)
        limit = configuration.max_people_per_run
        if len(tasks) > limit:
            return AgentPlan(clarification=ClarificationSchema(code=ClarificationCode.TOO_MANY_PEOPLE, limit=limit))
        return await self._create_planner(configuration).plan(message, tasks, toolbox)

    def _create_toolbox(self, configuration: AgentConfigurationSchema) -> AgentToolbox:
        return AgentToolbox(
            self._directory, self._policy_source, self._access, configuration.enabled_tools, self._policy_search
        )

    def _create_item_builder(
        self, toolbox: AgentToolbox, configuration: AgentConfigurationSchema, actor: Actor
    ) -> RunItemBuilder:
        return RunItemBuilder(toolbox, self._access, actor, can_create_drafts=configuration.can_create_drafts)

    def _create_planner(self, configuration: AgentConfigurationSchema) -> AgentPlanner:
        rule_based = RuleBasedPlanner()
        if self._llm_planner_factory is None:
            return rule_based
        return self._llm_planner_factory(configuration.model, configuration.max_tool_calls, rule_based)

    async def _find_open_item(
        self, run_id: str, position: int, actor: Actor
    ) -> tuple[AgentRunSchema, AgentRunItemSchema]:
        run = await self._runs.get(run_id)
        if run.created_by_id != actor.user_id and not actor.is_it_admin:
            raise PermissionDeniedError(f"Lượt chạy {run_id} thuộc về người khác.")
        item = next((item for item in run.items if item.position == position), None)
        if item is None:
            raise NotFoundError(f"Lượt chạy {run_id} không có dòng {position}.")
        if item.outcome is not AgentOutcome.NEEDS_CLARIFICATION:
            raise InvalidStateTransitionError(f"Dòng {position} của {run_id} đã được xử lý.")
        return run, item

    async def _find_chosen_employee(
        self, run: AgentRunSchema, item: AgentRunItemSchema, answer: ResolveRunItemInput
    ) -> EmployeeSchema | None:
        if answer.employee_id is None:
            return None
        others = [other.employee.id for other in run.items if other.employee and other.position != item.position]
        if answer.employee_id in others:
            raise InvalidRequestError(f"{answer.employee_id} đã có ở một dòng khác trong bảng.")
        return await self._directory.get_employee(answer.employee_id)

    async def _audit(self, action: AuditAction, items: Sequence[AgentRunItemSchema], detail: str, actor: Actor) -> None:
        request_ids = [item.request_id for item in items if item.request_id]
        payload: dict[str, object] = {
            "action": action,
            "outcome": AuditOutcome.SUCCEEDED,
            "role": actor.role,
            "actor_name": actor.name,
            "detail": detail,
        }
        # Each DRAFT has its own audit entry; this one points to a request only when there is just one.
        request_id = request_ids[0] if len(request_ids) == 1 else None
        await self.event_publisher.publish(
            DomainEvent(EventType.AGENT_RUN_COMPLETED, actor_id=actor.user_id, request_id=request_id, payload=payload)
        )
