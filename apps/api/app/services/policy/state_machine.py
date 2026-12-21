"""State pattern: the only legal moves of a policy version. A version never comes back once it is closed."""

from app.core.enums import PolicyEvent, PolicyVersionStatus
from app.core.exceptions import InvalidStateTransitionError

_TRANSITIONS: dict[tuple[PolicyVersionStatus, PolicyEvent], PolicyVersionStatus] = {
    (PolicyVersionStatus.DRAFT, PolicyEvent.EDIT): PolicyVersionStatus.DRAFT,
    (PolicyVersionStatus.DRAFT, PolicyEvent.SUBMIT): PolicyVersionStatus.PENDING_APPROVAL,
    (PolicyVersionStatus.DRAFT, PolicyEvent.DISCARD): PolicyVersionStatus.DISCARDED,
    (PolicyVersionStatus.PENDING_APPROVAL, PolicyEvent.WITHDRAW): PolicyVersionStatus.DRAFT,
    (PolicyVersionStatus.PENDING_APPROVAL, PolicyEvent.APPROVE): PolicyVersionStatus.ACTIVE,
    (PolicyVersionStatus.PENDING_APPROVAL, PolicyEvent.REJECT): PolicyVersionStatus.REJECTED,
    (PolicyVersionStatus.ACTIVE, PolicyEvent.SUPERSEDE): PolicyVersionStatus.SUPERSEDED,
}

OPEN_STATUSES = frozenset({PolicyVersionStatus.DRAFT, PolicyVersionStatus.PENDING_APPROVAL})


def next_policy_status(current: PolicyVersionStatus, event: PolicyEvent) -> PolicyVersionStatus:
    next_status = _TRANSITIONS.get((current, event))
    if next_status is None:
        raise InvalidStateTransitionError(f"Phiên bản luật đang ở trạng thái {current} nên không thể {event}.")
    return next_status
