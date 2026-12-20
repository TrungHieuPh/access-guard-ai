"""State pattern: the only legal moves of an access request. Anything else is rejected (no skipping steps)."""

from app.core.enums import RequestEvent, RequestStatus
from app.core.exceptions import InvalidStateTransitionError

_TRANSITIONS: dict[tuple[RequestStatus, RequestEvent], RequestStatus] = {
    (RequestStatus.DRAFT, RequestEvent.RUN_DRY_RUN): RequestStatus.DRY_RUN,
    (RequestStatus.DRY_RUN, RequestEvent.RUN_DRY_RUN): RequestStatus.DRY_RUN,
    (RequestStatus.DRY_RUN, RequestEvent.SUBMIT_FOR_APPROVAL): RequestStatus.PENDING_HITL,
    (RequestStatus.PENDING_HITL, RequestEvent.APPROVE): RequestStatus.EXECUTED,
    (RequestStatus.PENDING_HITL, RequestEvent.REJECT): RequestStatus.REJECTED,
    (RequestStatus.EXECUTED, RequestEvent.ROLLBACK): RequestStatus.ROLLED_BACK,
}


class AccessRequestStateMachine:
    def can_apply(self, current: RequestStatus, event: RequestEvent) -> bool:
        return (current, event) in _TRANSITIONS

    def next_status(self, current: RequestStatus, event: RequestEvent) -> RequestStatus:
        next_status = _TRANSITIONS.get((current, event))
        if next_status is None:
            raise InvalidStateTransitionError(f"Cannot {event} a request in status {current}")
        return next_status
