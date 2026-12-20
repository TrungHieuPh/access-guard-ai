"""Pure rules that turn a request type + role baseline into the target permission set, and annotate the plan."""

from app.core.enums import ChangeAction, RequestType
from app.schemas.account import AccountPermissionSchema, PlannedChangeSchema

HANDOVER_NOTE = "Tạm giữ 30 ngày để bàn giao"
DRIFT_NOTE = "Ngoài baseline (drift)"

PermissionSet = frozenset[AccountPermissionSchema]


def resolve_target_permissions(
    request_type: RequestType,
    current: PermissionSet,
    target_baseline: PermissionSet,
    should_keep_old_access: bool,
) -> PermissionSet:
    """Offboarding ends with nothing; a transfer with handover keeps the old access on top of the new baseline."""
    if request_type is RequestType.OFFBOARDING:
        return frozenset()
    if request_type is RequestType.INTERNAL_TRANSFER and should_keep_old_access:
        return target_baseline | current
    return target_baseline


def _note_for(
    change: PlannedChangeSchema,
    request_type: RequestType,
    target_baseline: PermissionSet,
    previous_baseline: PermissionSet,
) -> str | None:
    if change.action is ChangeAction.KEEP and change.permission not in target_baseline:
        return HANDOVER_NOTE
    is_revoke_outside_baseline = (
        change.action is ChangeAction.REVOKE
        and request_type is not RequestType.OFFBOARDING
        and change.permission not in previous_baseline
    )
    return DRIFT_NOTE if is_revoke_outside_baseline else None


def annotate_planned_changes(
    changes: list[PlannedChangeSchema],
    request_type: RequestType,
    target_baseline: PermissionSet,
    previous_baseline: PermissionSet,
) -> list[PlannedChangeSchema]:
    """Adds a human-readable note to kept-for-handover and out-of-baseline (drift) lines."""
    return [
        change.model_copy(update={"note": _note_for(change, request_type, target_baseline, previous_baseline)})
        for change in changes
    ]
