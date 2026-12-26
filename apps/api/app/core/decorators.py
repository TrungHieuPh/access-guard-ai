"""Decorator pattern: wraps state-mutating service methods with a role check, timing and an audit event.

Convention for decorated methods: `async def method(self, request_id: str, *, actor: Actor)`,
where `self` exposes `event_publisher: AuditEventPublisher`. Actions that are not about a request leave request_id out.
"""

from collections.abc import Awaitable, Callable, Collection
from functools import wraps
from time import perf_counter
from typing import overload

from app.core.enums import AuditAction, AuditOutcome, Role
from app.core.exceptions import PermissionDeniedError
from app.core.security import Actor
from app.services.events.publisher import AuditEventPublisher, DomainEvent, EventType

IT_ADMIN_ONLY = frozenset({Role.IT_ADMIN})


def _resolve_context(
    args: tuple[object, ...], kwargs: dict[str, object]
) -> tuple[AuditEventPublisher, str | None, Actor]:
    publisher = getattr(args[0], "event_publisher", None) if args else None
    request_id = args[1] if len(args) > 1 else None
    actor = kwargs.get("actor")
    if not isinstance(publisher, AuditEventPublisher):
        raise TypeError("audited_admin_action needs an owner with an `event_publisher`")
    if not isinstance(request_id, str | None) or not isinstance(actor, Actor):
        raise TypeError("audited_admin_action needs (self, [request_id: str], *, actor: Actor)")
    return publisher, request_id, actor


def _audit_event(
    action: AuditAction, request_id: str | None, actor: Actor, outcome: AuditOutcome, **extra: object
) -> DomainEvent:
    payload: dict[str, object] = {
        "action": action,
        "outcome": outcome,
        "role": actor.role,
        "actor_name": actor.name,
        **extra,
    }
    return DomainEvent(EventType.ADMIN_ACTION_RECORDED, actor_id=actor.user_id, request_id=request_id, payload=payload)


# Without describe_result, R appears only in the returned decorator, so it is bound to each decorated method.
@overload
def audited_admin_action[**P, R](
    action: AuditAction,
    describe_result: None = None,
    allowed_roles: Collection[Role] = IT_ADMIN_ONLY,
) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]: ...


@overload
def audited_admin_action[**P, R](
    action: AuditAction,
    describe_result: Callable[[R], str],
    allowed_roles: Collection[Role] = IT_ADMIN_ONLY,
) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]: ...


def audited_admin_action[**P, R](
    action: AuditAction,
    describe_result: Callable[[R], str] | None = None,
    allowed_roles: Collection[Role] = IT_ADMIN_ONLY,
) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]:
    def decorate(func: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            publisher, request_id, actor = _resolve_context(args, kwargs)
            if actor.role not in allowed_roles:
                denial = f"{action} requires role {' or '.join(sorted(allowed_roles))}"
                await publisher.publish(_audit_event(action, request_id, actor, AuditOutcome.DENIED, error=denial))
                raise PermissionDeniedError(denial)
            started_at = perf_counter()
            try:
                result = await func(*args, **kwargs)
            except Exception as error:
                elapsed_ms = round((perf_counter() - started_at) * 1000)
                failed = _audit_event(
                    action, request_id, actor, AuditOutcome.FAILED, error=str(error), elapsed_ms=elapsed_ms
                )
                await publisher.publish(failed)
                raise
            elapsed_ms = round((perf_counter() - started_at) * 1000)
            extra: dict[str, object] = {"detail": describe_result(result)} if describe_result else {}
            await publisher.publish(
                _audit_event(action, request_id, actor, AuditOutcome.SUCCEEDED, elapsed_ms=elapsed_ms, **extra)
            )
            return result

        return wrapper

    return decorate
