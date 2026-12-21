from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol


class EventType(StrEnum):
    ADMIN_ACTION_RECORDED = "ADMIN_ACTION_RECORDED"
    REQUEST_STATUS_CHANGED = "REQUEST_STATUS_CHANGED"
    SOD_CONFLICT_DETECTED = "SOD_CONFLICT_DETECTED"
    GHOST_ACCOUNT_DETECTED = "GHOST_ACCOUNT_DETECTED"
    DRIFT_SCAN_COMPLETED = "DRIFT_SCAN_COMPLETED"
    AGENT_RUN_COMPLETED = "AGENT_RUN_COMPLETED"


@dataclass(frozen=True)
class DomainEvent:
    event_type: EventType
    actor_id: str | None
    request_id: str | None
    payload: Mapping[str, object] = field(default_factory=dict)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class EventListener(Protocol):
    async def handle(self, event: DomainEvent) -> None: ...


class AuditEventPublisher:
    """Delivers each event to every listener, in order. A failing listener propagates (audit must not be lost)."""

    def __init__(self) -> None:
        self._listeners: list[EventListener] = []

    def subscribe(self, listener: EventListener) -> None:
        self._listeners.append(listener)

    async def publish(self, event: DomainEvent) -> None:
        for listener in self._listeners:
            await listener.handle(event)
