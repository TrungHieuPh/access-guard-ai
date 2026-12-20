"""Pure helpers for the hash-chained audit log: each entry's hash covers its content and the previous hash."""

from collections.abc import Sequence
from datetime import datetime
from hashlib import sha256

from app.core.enums import AuditOutcome
from app.schemas.request import AuditLogSchema
from app.services.events.publisher import DomainEvent

GENESIS_HASH = "0" * 64
SYSTEM_ACTOR = "SYSTEM"


def compute_audit_hash(
    previous_hash: str, at: datetime, actor: str, action: str, request_id: str | None, detail: str
) -> str:
    body = "|".join((previous_hash, at.isoformat(), actor, action, request_id or "", detail))
    return sha256(body.encode("utf-8")).hexdigest()


def _describe_action(event: DomainEvent) -> str:
    action = str(event.payload.get("action", event.event_type))
    outcome = event.payload.get("outcome", AuditOutcome.SUCCEEDED)
    return action if outcome == AuditOutcome.SUCCEEDED else f"{action}_{outcome}"


def _describe_detail(event: DomainEvent) -> str:
    payload = event.payload
    if "error" in payload:
        return str(payload["error"])
    if "detail" in payload:
        return str(payload["detail"])
    if "elapsed_ms" in payload:
        return f"Hoàn tất trong {payload['elapsed_ms']} ms"
    return ""


def build_audit_log(event: DomainEvent, sequence: int, previous_hash: str) -> AuditLogSchema:
    actor = str(event.payload.get("actor_name") or event.actor_id or SYSTEM_ACTOR)
    action = _describe_action(event)
    detail = _describe_detail(event)
    return AuditLogSchema(
        id=f"LOG-{sequence:04d}",
        at=event.occurred_at,
        actor=actor,
        actor_role=str(event.payload.get("role", SYSTEM_ACTOR)),
        action=action,
        request_id=event.request_id,
        detail=detail,
        prev_hash=previous_hash,
        hash=compute_audit_hash(previous_hash, event.occurred_at, actor, action, event.request_id, detail),
    )


def is_audit_chain_intact(entries_oldest_first: Sequence[AuditLogSchema]) -> bool:
    """True when no entry was edited, removed or reordered since it was appended."""
    previous_hash = GENESIS_HASH
    for entry in entries_oldest_first:
        expected = compute_audit_hash(
            previous_hash, entry.at, entry.actor, entry.action, entry.request_id, entry.detail
        )
        if entry.prev_hash != previous_hash or entry.hash != expected:
            return False
        previous_hash = entry.hash
    return True
