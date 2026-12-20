"""Pure before/after diff of permissions. Deterministic, no I/O, no AI."""

from app.core.enums import ChangeAction
from app.schemas.account import AccountPermissionSchema, PlannedChangeSchema


def _sort_key(permission: AccountPermissionSchema) -> tuple[str, str, str]:
    return (permission.system.value, permission.resource, permission.permission)


def compute_permission_diff(
    current: frozenset[AccountPermissionSchema],
    target: frozenset[AccountPermissionSchema],
) -> list[PlannedChangeSchema]:
    """ADD what only the target has, KEEP the overlap, REVOKE what only the current set has."""
    groups = (
        (ChangeAction.ADD, target - current),
        (ChangeAction.KEEP, current & target),
        (ChangeAction.REVOKE, current - target),
    )
    return [
        PlannedChangeSchema(permission=permission, action=action)
        for action, permissions in groups
        for permission in sorted(permissions, key=_sort_key)
    ]
