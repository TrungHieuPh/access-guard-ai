"""Turns what the planner understood about one person into one row of the run. Everything here is deterministic.

The planner is never trusted: the person, the role and the SoD rules are checked again, CRITICAL conflicts are avoided
or stop that person, and the only thing ever written is a DRAFT request. One person's problem never stops the others.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.core.enums import AgentOutcome, ClarificationCode, EmployeeStatus, RequestType, Severity
from app.core.exceptions import DomainError
from app.core.security import Actor
from app.schemas.agent import AgentRunItemSchema, ClarificationSchema, ResolveRunItemInput
from app.schemas.request import AccessRequestSchema, CreateRequestInput, DryRunResultSchema, EmployeeSchema
from app.services.agent.person_tasks import PersonTask
from app.services.agent.planner import ChangeIntent, PlannedPerson
from app.services.agent.toolbox import MAX_EMPLOYEE_MATCHES, AccessInspector, AgentToolbox

DROPPED_OLD_ACCESS_NOTE = "(Agent đã bỏ phần giữ quyền cũ để tránh {rules}.)"


class AgentAccessGateway(AccessInspector, Protocol):
    """The slice of ProvisioningFacade the agent gets: two reads and the creation of a DRAFT."""

    async def create_request(self, request_input: CreateRequestInput, *, actor: Actor) -> AccessRequestSchema: ...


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


def _can_apply(employee: EmployeeSchema, intent: ChangeIntent) -> bool:
    if intent.request_type not in (RequestType.OFFBOARDING, RequestType.INTERNAL_TRANSFER):
        return True
    is_terminated = employee.status is EmployeeStatus.TERMINATED
    is_moving_nowhere = intent.request_type is RequestType.INTERNAL_TRANSFER and employee.job_role == intent.to_role
    return not is_terminated and not is_moving_nowhere


def narrow_namesakes(
    candidates: Sequence[EmployeeSchema], intent: ChangeIntent, reserved_ids: Collection[str]
) -> list[EmployeeSchema]:
    """Drops the namesakes the change makes no sense for. Someone the message names elsewhere is never assumed."""
    if len(candidates) < 2:
        return list(candidates)
    possible = [employee for employee in candidates if _can_apply(employee, intent)]
    is_taken = len(possible) == 1 and possible[0].id in reserved_ids
    return list(candidates) if not possible or is_taken else possible


def _ask_who(person: PlannedPerson, candidates: Sequence[EmployeeSchema]) -> ClarificationSchema | None:
    if not candidates:
        return ClarificationSchema(code=ClarificationCode.EMPLOYEE_NOT_FOUND)
    options = list(candidates[:MAX_EMPLOYEE_MATCHES])
    if person.task.is_contradictory:
        return ClarificationSchema(code=ClarificationCode.EMPLOYEE_MISMATCH, employee_options=options)
    if len(candidates) > 1:
        return ClarificationSchema(code=ClarificationCode.EMPLOYEE_AMBIGUOUS, employee_options=options)
    return None


class RunItemBuilder:
    """One per run."""

    def __init__(
        self, toolbox: AgentToolbox, access: AgentAccessGateway, actor: Actor, *, can_create_drafts: bool
    ) -> None:
        self._toolbox = toolbox
        self._access = access
        self._actor = actor
        self._can_create_drafts = can_create_drafts

    async def build_all(self, people: Sequence[PlannedPerson]) -> list[AgentRunItemSchema]:
        reserved_ids = {person.task.candidates[0].id for person in people if person.task.is_identified}
        return [await self.build(position, person, reserved_ids) for position, person in enumerate(people, start=1)]

    async def build(
        self, position: int, person: PlannedPerson, reserved_ids: Collection[str] = ()
    ) -> AgentRunItemSchema:
        task, intent = person.task, person.intent
        candidates = narrow_namesakes(task.candidates, intent, reserved_ids)
        problem = _ask_who(person, candidates)
        employee = None if problem else candidates[0]
        item = AgentRunItemSchema(
            position=position,
            mention=task.label,
            text=task.text,
            outcome=AgentOutcome.NEEDS_CLARIFICATION,
            employee=employee,
            request_type=intent.request_type,
            to_role=intent.to_role,
            handover_keep_old_access=_is_keeping_old_access(task, intent),
            clarification=problem,
            rationale=intent.rationale,
        )
        if task.is_bystander:
            return item.model_copy(update={"outcome": AgentOutcome.NO_CHANGE, "clarification": None})
        if employee is None:
            return item
        if question := self._ask_what(employee, intent):
            return item.model_copy(update={"clarification": question})
        return await self._propose(item, employee)

    def _ask_what(self, employee: EmployeeSchema, intent: ChangeIntent) -> ClarificationSchema | None:
        if intent.request_type is None:
            return ClarificationSchema(code=ClarificationCode.REQUEST_TYPE_UNCLEAR)
        if intent.request_type is RequestType.OFFBOARDING:
            return None
        is_transfer = intent.request_type is RequestType.INTERNAL_TRANSFER
        if is_transfer and employee.status is EmployeeStatus.TERMINATED:
            return ClarificationSchema(code=ClarificationCode.EMPLOYEE_TERMINATED)
        roles = [role.job_role for role in self._toolbox.get_job_roles()]
        if intent.to_role in roles:
            return None
        return ClarificationSchema(
            code=ClarificationCode.ROLE_UNCLEAR,
            role_options=list(intent.role_options) or roles,
        )

    async def _propose(self, item: AgentRunItemSchema, employee: EmployeeSchema) -> AgentRunItemSchema:
        if item.request_type is None:
            return item
        proposal = CreateRequestInput(
            type=item.request_type,
            employee_id=employee.id,
            to_role=item.to_role,
            handover_keep_old_access=item.handover_keep_old_access,
            reason=item.text,
        )
        try:
            verified = await self._find_safe_proposal(proposal)
            return await self._finish(item, verified)
        except DomainError as error:
            failure = ClarificationSchema(code=ClarificationCode.CHECK_FAILED, question=str(error))
            return item.model_copy(update={"clarification": failure})

    async def _finish(self, item: AgentRunItemSchema, verified: _VerifiedProposal) -> AgentRunItemSchema:
        checked: dict[str, object] = {
            "handover_keep_old_access": verified.proposal.handover_keep_old_access,
            "reason": verified.proposal.reason,
            "simulation": verified.simulation,
            "avoided_rule_ids": list(verified.avoided_rule_ids),
            # The planner explained the original request, which is no longer what is proposed.
            "rationale": None if verified.avoided_rule_ids else item.rationale,
        }
        if verified.is_blocked:
            return item.model_copy(update={**checked, "outcome": AgentOutcome.BLOCKED})
        if not self._can_create_drafts:
            return item.model_copy(update={**checked, "outcome": AgentOutcome.PROPOSED})
        draft = await self._access.create_request(verified.proposal, actor=self._actor)
        return item.model_copy(update={**checked, "outcome": AgentOutcome.DRAFT_CREATED, "request_id": draft.id})

    async def _find_safe_proposal(self, proposal: CreateRequestInput) -> _VerifiedProposal:
        """Keeping the old access is the one thing that can be given up without changing what was asked for."""
        requested = _VerifiedProposal(proposal, await self._toolbox.simulate(proposal))
        if not requested.is_blocked or not proposal.handover_keep_old_access:
            return requested
        avoided_rule_ids = _blocking_rule_ids(requested.simulation)
        safer = _drop_old_access(proposal, avoided_rule_ids)
        return _VerifiedProposal(safer, await self._toolbox.simulate(safer), avoided_rule_ids)


def _is_keeping_old_access(task: PersonTask, intent: ChangeIntent) -> bool:
    """While the request type is still unknown the wish is remembered, for when the user picks a transfer."""
    if intent.request_type is None:
        return task.is_keeping_old_access
    return intent.is_keeping_old_access


def answer_item(
    item: AgentRunItemSchema, answer: ResolveRunItemInput, employee: EmployeeSchema | None
) -> PlannedPerson:
    """The stored row plus the user's answer as planner output, so that it goes through the very same checks."""
    question = item.clarification
    known = [item.employee] if item.employee else question.employee_options if question else []
    is_mismatch = question is not None and question.code is ClarificationCode.EMPLOYEE_MISMATCH
    request_type = answer.request_type or item.request_type
    is_transfer = request_type is RequestType.INTERNAL_TRANSFER
    task = PersonTask(
        label=item.mention,
        candidates=(employee,) if employee else tuple(known),
        text=item.text,
        action_text=item.text,
        is_contradictory=is_mismatch and employee is None,
        is_keeping_old_access=item.handover_keep_old_access,
    )
    intent = ChangeIntent(
        request_type=request_type,
        to_role=None if request_type is RequestType.OFFBOARDING else answer.to_role or item.to_role,
        is_keeping_old_access=is_transfer and item.handover_keep_old_access,
    )
    return PlannedPerson(task, intent)
