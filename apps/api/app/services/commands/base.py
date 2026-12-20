"""Command pattern: every permission change is a command that can be previewed, executed and undone."""

from abc import ABC, abstractmethod

from app.core.enums import SystemType
from app.schemas.account import AccountPermissionSchema, PlannedChangeSchema

PermissionSnapshot = dict[SystemType, frozenset[AccountPermissionSchema]]


class ProvisioningCommand(ABC):
    @abstractmethod
    async def dry_run(self) -> list[PlannedChangeSchema]:
        """Compute the plan. Read-only: must never mutate any system."""

    @abstractmethod
    async def execute(self) -> PermissionSnapshot:
        """Apply the plan and return the pre-change snapshot, which the caller persists for rollback."""

    @abstractmethod
    async def rollback(self, snapshot: PermissionSnapshot) -> None:
        """Restore every system to the given pre-change snapshot."""
