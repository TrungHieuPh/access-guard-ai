"""Provisioner contracts, split by capability (ISP): read-only vs state-mutating."""

from abc import ABC, abstractmethod
from typing import ClassVar

from app.core.enums import SystemType
from app.schemas.account import AccountPermissionSchema, PlannedChangeSchema
from app.services.provisioners.adapter import SystemAccountAdapter
from app.services.rule_engine.diff import compute_permission_diff


class AccountReader(ABC):
    """Read-only access to one system. Safe to call during dry-run."""

    @abstractmethod
    async def list_accounts(self, employee_id: str) -> frozenset[AccountPermissionSchema]: ...

    async def get_diff(self, employee_id: str, target: frozenset[AccountPermissionSchema]) -> list[PlannedChangeSchema]:
        current = await self.list_accounts(employee_id)
        return compute_permission_diff(current, target)


class AccountWriter(ABC):
    """State-mutating access. Only ProvisioningCommand.execute/rollback may call these."""

    @abstractmethod
    async def grant(self, employee_id: str, permission: AccountPermissionSchema) -> None: ...

    @abstractmethod
    async def revoke(self, employee_id: str, permission: AccountPermissionSchema) -> None: ...

    @abstractmethod
    async def rollback(self, employee_id: str, snapshot: frozenset[AccountPermissionSchema]) -> None:
        """Restore the permissions captured before execute."""


class BaseProvisioner(AccountReader, AccountWriter, ABC):
    """One strategy per system. Subclasses must be interchangeable (LSP): same inputs, same output types."""

    system_type: ClassVar[SystemType]
    adapter: ClassVar[SystemAccountAdapter]
