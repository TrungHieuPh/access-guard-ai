from app.services.events.audit_chain import GENESIS_HASH, build_audit_log
from app.services.events.publisher import DomainEvent, EventType
from app.services.repositories import AuditLogRepository

_AUDITED_EVENT_TYPES = frozenset(
    {
        EventType.ADMIN_ACTION_RECORDED,
        EventType.REQUEST_STATUS_CHANGED,
        EventType.DRIFT_SCAN_COMPLETED,
        EventType.AGENT_RUN_COMPLETED,
    }
)


class AuditLogListener:
    """Appends a hash-chained, append-only row to audit_logs."""

    def __init__(self, audit_logs: AuditLogRepository) -> None:
        self._audit_logs = audit_logs

    async def handle(self, event: DomainEvent) -> None:
        if event.event_type not in _AUDITED_EVENT_TYPES:
            return
        last_entry = await self._audit_logs.get_last()
        previous_hash = last_entry.hash if last_entry else GENESIS_HASH
        sequence = await self._audit_logs.count() + 1
        await self._audit_logs.append(build_audit_log(event, sequence, previous_hash))


class DashboardAlertListener:
    """Turns SOD_CONFLICT_DETECTED / GHOST_ACCOUNT_DETECTED into dashboard alerts."""

    async def handle(self, event: DomainEvent) -> None:
        raise NotImplementedError


class LangfuseTraceListener:
    """Sends a trace span to Langfuse for observability."""

    async def handle(self, event: DomainEvent) -> None:
        raise NotImplementedError
