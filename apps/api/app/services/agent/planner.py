"""Strategy pattern: a planner reads what the message asks for each person. Who those people are is already fixed.

Nothing here is trusted: AgentService checks and simulates every intent before it becomes a DRAFT.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from app.core.enums import AgentEngine, ClarificationCode, RequestType
from app.schemas.agent import ClarificationSchema, JobRoleOptionSchema
from app.schemas.job_role import JobRoleSchema
from app.services.agent.person_tasks import PersonTask
from app.services.agent.text_matching import detect_request_types, is_moving, is_refusing_change, match_job_roles
from app.services.agent.toolbox import AgentToolbox


@dataclass(frozen=True)
class ChangeIntent:
    """The change asked for one person. What could not be read stays None, and the user is asked for it."""

    request_type: RequestType | None = None
    to_role: JobRoleSchema | None = None
    role_options: tuple[JobRoleSchema, ...] = ()
    """The roles that the text may mean, when there is more than one."""
    is_keeping_old_access: bool = False
    rationale: str | None = None

    @property
    def is_complete(self) -> bool:
        if self.request_type is RequestType.OFFBOARDING:
            return True
        return self.request_type is not None and self.to_role is not None


@dataclass(frozen=True)
class PlannedPerson:
    task: PersonTask
    intent: ChangeIntent


@dataclass(frozen=True)
class AgentPlan:
    people: tuple[PlannedPerson, ...] = ()
    clarification: ClarificationSchema | None = None
    """Set when nobody was found, so there is nothing to show per person."""
    engine: AgentEngine = AgentEngine.RULE_BASED
    is_fallback: bool = False


class AgentPlanner(Protocol):
    async def plan(self, message: str, tasks: Sequence[PersonTask], toolbox: AgentToolbox) -> AgentPlan: ...


def _drop_current_roles(task: PersonTask, roles: list[JobRoleOptionSchema]) -> list[JobRoleOptionSchema]:
    """ "from Accountant to Finance Manager" names two roles; the one already held is not the target."""
    if len(roles) < 2:
        return roles
    current = {employee.job_role for employee in task.candidates}
    return [role for role in roles if role.job_role not in current] or roles


def _read_request_type(task: PersonTask, has_role: bool, inherited: RequestType | None) -> RequestType | None:
    """Inherited: "Chuyển Châu lên Finance Manager, Huy sang Tech Lead". Never without a role of one's own."""
    if is_refusing_change(task.action_text):
        return None
    found = detect_request_types(task.action_text)
    if len(found) == 1:
        return found[0]
    if found or not has_role:
        return None
    if inherited not in (None, RequestType.OFFBOARDING):
        return inherited
    return RequestType.INTERNAL_TRANSFER if is_moving(task.action_text) else None


def _read_intent(task: PersonTask, roles: Sequence[JobRoleOptionSchema], inherited: RequestType | None) -> ChangeIntent:
    named_roles = match_job_roles(task.action_text, roles)
    request_type = _read_request_type(task, bool(named_roles), inherited)
    if request_type is RequestType.OFFBOARDING:
        return ChangeIntent(request_type)
    targets = _drop_current_roles(task, named_roles)
    return ChangeIntent(
        request_type=request_type,
        to_role=targets[0].job_role if len(targets) == 1 else None,
        role_options=tuple(role.job_role for role in targets) if len(targets) > 1 else (),
        is_keeping_old_access=request_type is RequestType.INTERNAL_TRANSFER and task.is_keeping_old_access,
    )


def read_intents(tasks: Sequence[PersonTask], roles: Sequence[JobRoleOptionSchema]) -> list[ChangeIntent]:
    """Keyword rules, one intent per task. Anything ambiguous is left open instead of guessed."""
    intents: list[ChangeIntent] = []
    inherited: RequestType | None = None
    for task in tasks:
        intent = ChangeIntent() if task.is_bystander else _read_intent(task, roles, inherited)
        inherited = intent.request_type or inherited
        intents.append(intent)
    return intents


def explain_missing_people(message: str) -> ClarificationSchema:
    has_one_type = len(detect_request_types(message)) == 1
    return ClarificationSchema(
        code=ClarificationCode.EMPLOYEE_NOT_FOUND if has_one_type else ClarificationCode.REQUEST_TYPE_UNCLEAR
    )


def _needs_roles(tasks: Sequence[PersonTask]) -> bool:
    targets = [task for task in tasks if not task.is_bystander]
    return any(detect_request_types(task.action_text) != [RequestType.OFFBOARDING] for task in targets)


class RuleBasedPlanner:
    """Keyword matching. Used without an API key and as the LLM's fallback."""

    async def plan(self, message: str, tasks: Sequence[PersonTask], toolbox: AgentToolbox) -> AgentPlan:
        if not tasks:
            return AgentPlan(clarification=explain_missing_people(message))
        roles = await toolbox.list_job_roles() if _needs_roles(tasks) else []
        intents = read_intents(tasks, roles)
        return AgentPlan(tuple(PlannedPerson(task, intent) for task, intent in zip(tasks, intents, strict=True)))
