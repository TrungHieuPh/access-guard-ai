"""Lists resources hit by a revoke: owned repos, open PRs, assigned tickets, shared drives, ERP approvals."""

from dataclasses import dataclass

from app.core.enums import ChangeAction, ImpactKind, SystemType
from app.schemas.account import PlannedChangeSchema


@dataclass(frozen=True)
class ImpactedResource:
    system: SystemType
    kind: ImpactKind
    name: str
    detail: str | None = None


def build_blast_radius(
    changes: list[PlannedChangeSchema], owned_assets: list[ImpactedResource]
) -> list[ImpactedResource]:
    """Pure: an owned asset is impacted when the plan revokes anything in the asset's system."""
    revoked_systems = {change.permission.system for change in changes if change.action is ChangeAction.REVOKE}
    return [asset for asset in owned_assets if asset.system in revoked_systems]
