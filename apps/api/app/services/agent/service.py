"""Runs the agent and manages it (switches, model, tools, history).

After planning everything is deterministic: the proposal is simulated again, CRITICAL SoD conflicts are avoided or
stop the run, and the only thing ever written is a DRAFT request.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from time import perf_counter
from typing import Protocol

from app.core.decorators import audited_admin_action
from app.core.enums import (
    AgentEngine,
    AgentOutcome,
    AgentToolName,
    AuditAction,
    AuditOutcome,
    ClarificationCode,
    EmployeeStatus,
    RequestType,
    Severity,
)
from app.core.exceptions import AgentDisabledError, InvalidRequestError, NotFoundError
from app.core.security import Actor
from app.schemas.agent import (
    DEFAULT_TOOL_CALLS,
    AgentConfigurationSchema,
    AgentOverviewSchema,
    AgentRunSchema,
    AgentToolSchema,
    UpdateAgentConfigurationInput,
)
from app.schemas.request import AccessRequestSchema, CreateRequestInput, DryRunResultSchema, EmployeeSchema
from app.services.agent.llm_planner import LlmPlannerFactory
from app.services.agent.planner import AgentDecision, AgentPlanner, RuleBasedPlanner, ask
from app.services.agent.toolbox import REQUIRED_TOOLS, AccessInspector, AgentToolbox
from app.services.events.publisher import AuditEventPublisher, DomainEvent, EventType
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


class AgentAccessGateway(AccessInspector, Protocol):
    """The slice of ProvisioningFacade the agent gets: two reads and the creation of a DRAFT."""

    async def create_request(self, request_input: CreateRequestInput, *, actor: Actor) -> AccessRequestSchema: ...


DROPPED_OLD_ACCESS_NOTE = "(Agent đã bỏ phần giữ quyền cũ để tránh {rules}.)"


@dataclass(frozen=True)
class _VerifiedProposal:
    proposal: CreateRequestInput
    simulation: DryRunResultSchema
    avoided_rule_ids: tuple[str, ...] = ()

    @property
    def is_blocked(self) -> bool:
        return bool(_blocking_rule_ids(self.simulation))


def _blocking_rule_ids(simulation: DryRunResultSchema) -> tuple[str, ...]:
    return tuple(item.rule_id for item in simulation.sod_violations if item.severity is Severity.CRITICAL)


def _drop_old_access(proposal: CreateRequestInput, avoided_rule_ids: tuple[str, ...]) -> CreateRequestInput:
    """The reason must say so too: approvers read it next to a diff that no longer keeps the old access."""
    note = DROPPED_OLD_ACCESS_NOTE.format(rules=", ".join(avoided_rule_ids))
    reason = f"{proposal.reason} {note}" if proposal.reason else note
    return proposal.model_copy(update={"handover_keep_old_access": False, "reason": reason})


def build_default_configuration(model: str) -> AgentConfigurationSchema:
    return AgentConfigurationSchema(
        is_enabled=True,
        can_create_drafts=True,
        model=model,
        max_tool_calls=DEFAULT_TOOL_CALLS,
        enabled_tools=list(AgentToolName),
    )


def _describe_configuration(configuration: AgentConfigurationSchema) -> str:
    disabled_tools = [tool for tool in AgentToolName if tool not in configuration.enabled_tools]
    return (
        f"Agent {'bật' if configuration.is_enabled else 'tắt'}; "
        f"tạo nháp: {'có' if configuration.can_create_drafts else 'không'}; model {configuration.model}; "
        f"tối đa {configuration.max_tool_calls} lượt gọi; công cụ tắt: {', '.join(disabled_tools) or 'không'}"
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
    ) -> None:
        self.event_publisher = event_publisher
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

    async def list_runs(self, *, actor: Actor, limit: int) -> list[AgentRunSchema]:
        """IT_ADMIN oversees every run; everyone else sees their own."""
        return await self._runs.list_newest_first(limit=limit, actor_id=None if actor.is_it_admin else actor.user_id)

    # ---- running -----------------------------------------------------------------
    async def run(self, message: str, *, actor: Actor) -> AgentRunSchema:
        configuration = await self._configurations.get()
        if not configuration.is_enabled:
            raise AgentDisabledError("Agent đang tắt. Hãy tạo yêu cầu bằng form hoặc liên hệ IT Admin.")
        started_at = perf_counter()
        toolbox = AgentToolbox(self._directory, self._policy_source, self._access, configuration.enabled_tools)
        decision = await self._create_planner(configuration).plan(message, toolbox)
        result = await self._resolve(decision, toolbox, can_create_drafts=configuration.can_create_drafts, actor=actor)
        run = AgentRunSchema.model_validate(
            {
                "id": await self._runs.next_run_id(),
                "message": message,
                "engine": decision.engine,
                "is_fallback": decision.is_fallback,
                "rationale": decision.rationale,
                "steps": toolbox.steps,
                "created_by": actor.name,
                "created_by_id": actor.user_id,
                "created_at": datetime.now(UTC),
                "elapsed_ms": round((perf_counter() - started_at) * 1000),
                **result,
            }
        )
        await self._runs.save(run)
        await self._audit_run(run, actor)
        return run

    def _create_planner(self, configuration: AgentConfigurationSchema) -> AgentPlanner:
        rule_based = RuleBasedPlanner()
        if self._llm_planner_factory is None:
            return rule_based
        return self._llm_planner_factory(configuration.model, configuration.max_tool_calls, rule_based)

    async def _resolve(
        self, decision: AgentDecision, toolbox: AgentToolbox, *, can_create_drafts: bool, actor: Actor
    ) -> dict[str, object]:
        """Outcome fields of the run. The planner's proposal is never trusted: it is checked and simulated here."""
        if decision.proposal is None:
            return {"outcome": AgentOutcome.NEEDS_CLARIFICATION, "clarification": decision.clarification}
        employee, problem = await self._check_proposal(decision.proposal)
        if problem is not None:
            return {
                "outcome": AgentOutcome.NEEDS_CLARIFICATION,
                "employee": employee,
                "clarification": problem.clarification,
            }
        verified = await self._find_safe_proposal(decision.proposal, toolbox)
        result: dict[str, object] = {
            "employee": employee,
            "proposal": verified.proposal,
            "simulation": verified.simulation,
            "avoided_rule_ids": list(verified.avoided_rule_ids),
        }
        if verified.avoided_rule_ids:
            # The planner explained the original request, which is no longer what is proposed.
            result["rationale"] = None
        if verified.is_blocked:
            return {**result, "outcome": AgentOutcome.BLOCKED}
        if not can_create_drafts:
            return {**result, "outcome": AgentOutcome.PROPOSED}
        draft = await self._access.create_request(verified.proposal, actor=actor)
        return {**result, "outcome": AgentOutcome.DRAFT_CREATED, "request_id": draft.id}

    async def _check_proposal(self, proposal: CreateRequestInput) -> tuple[EmployeeSchema | None, AgentDecision | None]:
        try:
            employee = await self._directory.get_employee(proposal.employee_id)
        except NotFoundError:
            return None, ask(ClarificationCode.EMPLOYEE_NOT_FOUND)
        is_transfer = proposal.type is RequestType.INTERNAL_TRANSFER
        if is_transfer and employee.status is EmployeeStatus.TERMINATED:
            return employee, ask(ClarificationCode.EMPLOYEE_TERMINATED, [employee.full_name])
        if proposal.type is not RequestType.OFFBOARDING:
            roles = await self._directory.list_job_roles()
            if proposal.to_role not in roles:
                return employee, ask(ClarificationCode.ROLE_UNCLEAR, [role.title for role in roles])
        return employee, None

    async def _find_safe_proposal(self, proposal: CreateRequestInput, toolbox: AgentToolbox) -> _VerifiedProposal:
        """Keeping the old access is the one thing that can be given up without changing what was asked for."""
        requested = _VerifiedProposal(proposal, await toolbox.simulate(proposal))
        if not requested.is_blocked or not proposal.handover_keep_old_access:
            return requested
        avoided_rule_ids = _blocking_rule_ids(requested.simulation)
        safer = _drop_old_access(proposal, avoided_rule_ids)
        return _VerifiedProposal(safer, await toolbox.simulate(safer), avoided_rule_ids)

    async def _audit_run(self, run: AgentRunSchema, actor: Actor) -> None:
        payload: dict[str, object] = {
            "action": AuditAction.RUN_AGENT,
            "outcome": AuditOutcome.SUCCEEDED,
            "role": actor.role,
            "actor_name": actor.name,
            "detail": f"{run.id}: {run.outcome}; {len(run.steps)} bước chỉ đọc; {run.engine}",
        }
        await self.event_publisher.publish(
            DomainEvent(
                EventType.AGENT_RUN_COMPLETED, actor_id=actor.user_id, request_id=run.request_id, payload=payload
            )
        )
