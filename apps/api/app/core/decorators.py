"""Decorator pattern: wraps state-mutating facade methods with IT_ADMIN check, timing and an audit event.

Convention for decorated methods: `async def method(self, request_id: str, *, actor: Actor)`,
where `self` exposes `event_publisher: AuditEventPublisher`.
"""

from collections.abc import Awaitable, Callable
from functools import wraps
from time import perf_counter
from typing import ParamSpec, TypeVar

from app.core.enums import AuditAction, AuditOutcome
from app.core.exceptions import PermissionDeniedError
from app.core.security import Actor
from app.services.events.publisher import AuditEventPublisher, DomainEvent, EventType

P = ParamSpec("P")
R = TypeVar("R")


def _resolve_context(args: tuple[object, ...], kwargs: dict[str, object]) -> tuple[AuditEventPublisher, str, Actor]:
    publisher = getattr(args[0], "event_publisher", None) if args else None
    request_id = args[1] if len(args) > 1 else None
    actor = kwargs.get("actor")
    if not isinstance(publisher, AuditEventPublisher):
        raise TypeError("audited_admin_action needs an owner with an `event_publisher`")
    if not isinstance(request_id, str) or not isinstance(actor, Actor):
        raise TypeError("audited_admin_action needs (self, request_id: str, *, actor: Actor)")
    return publisher, request_id, actor


def _audit_event(
    action: AuditAction, request_id: str, actor: Actor, outcome: AuditOutcome, **extra: object
) -> DomainEvent:
    payload: dict[str, object] = {
        "action": action,
        "outcome": outcome,
        "role": actor.role,
        "actor_name": actor.name,
        **extra,
    }
    return DomainEvent(EventType.ADMIN_ACTION_RECORDED, actor_id=actor.user_id, request_id=request_id, payload=payload)


def audited_admin_action(action: AuditAction) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]:
    def decorate(func: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            publisher, request_id, actor = _resolve_context(args, kwargs)
            if not actor.is_it_admin:
                denial = f"{action} requires role IT_ADMIN"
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
            await publisher.publish(
                _audit_event(action, request_id, actor, AuditOutcome.SUCCEEDED, elapsed_ms=elapsed_ms)
            )
            return result

        return wrapper

    return decorate
