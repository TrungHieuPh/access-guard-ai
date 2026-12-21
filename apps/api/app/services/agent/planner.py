"""Strategy pattern: a planner turns a free-text message into one proposed change, or a question back to the user."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from app.core.enums import AgentEngine, ClarificationCode, RequestType
from app.schemas.agent import ClarificationSchema, EmployeeSummarySchema, JobRoleOptionSchema
from app.schemas.request import CreateRequestInput
from app.services.agent.text_matching import detect_request_types, is_asking_to_keep_old_access, match_job_roles
from app.services.agent.toolbox import AgentToolbox


@dataclass(frozen=True)
class AgentDecision:
    """Exactly one of `proposal` and `clarification` is set. A proposal is a suggestion: AgentService verifies it."""

    proposal: CreateRequestInput | None = None
    clarification: ClarificationSchema | None = None
    rationale: str | None = None
    engine: AgentEngine = AgentEngine.RULE_BASED
    is_fallback: bool = False


def ask(code: ClarificationCode, candidates: Sequence[str] = (), question: str | None = None) -> AgentDecision:
    return AgentDecision(clarification=ClarificationSchema(code=code, question=question, candidates=list(candidates)))


class AgentPlanner(Protocol):
    async def plan(self, message: str, toolbox: AgentToolbox) -> AgentDecision: ...


def _describe_employee(employee: EmployeeSummarySchema) -> str:
    return f"{employee.full_name} ({employee.id})"


class RuleBasedPlanner:
    """Keyword matching. Used without an API key and as the LLM's fallback; asks whenever the text is ambiguous."""

    async def plan(self, message: str, toolbox: AgentToolbox) -> AgentDecision:
        request_types = detect_request_types(message)
        if len(request_types) != 1:
            return ask(ClarificationCode.REQUEST_TYPE_UNCLEAR)
        employees = await toolbox.find_employees(message)
        if not employees:
            return ask(ClarificationCode.EMPLOYEE_NOT_FOUND)
        if len(employees) > 1:
            return ask(ClarificationCode.EMPLOYEE_AMBIGUOUS, [_describe_employee(item) for item in employees])
        return await self._propose(message, request_types[0], employees[0], toolbox)

    async def _propose(
        self, message: str, request_type: RequestType, employee: EmployeeSummarySchema, toolbox: AgentToolbox
    ) -> AgentDecision:
        if request_type is RequestType.OFFBOARDING:
            return AgentDecision(CreateRequestInput(type=request_type, employee_id=employee.id, reason=message))
        roles = await toolbox.list_job_roles()
        targets = self._drop_current_role(request_type, employee, match_job_roles(message, roles))
        if len(targets) != 1:
            return ask(ClarificationCode.ROLE_UNCLEAR, [role.title for role in targets or roles])
        proposal = CreateRequestInput(
            type=request_type,
            employee_id=employee.id,
            to_role=targets[0].job_role,
            handover_keep_old_access=(
                request_type is RequestType.INTERNAL_TRANSFER and is_asking_to_keep_old_access(message)
            ),
            reason=message,
        )
        return AgentDecision(proposal)

    def _drop_current_role(
        self, request_type: RequestType, employee: EmployeeSummarySchema, roles: list[JobRoleOptionSchema]
    ) -> list[JobRoleOptionSchema]:
        """ "from Accountant to Finance Manager" names two roles; the one already held is not the target."""
        if request_type is not RequestType.INTERNAL_TRANSFER or len(roles) < 2:
            return roles
        return [role for role in roles if (role.department, role.title) != (employee.department, employee.title)]
