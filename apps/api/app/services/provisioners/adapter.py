"""Adapter pattern: normalises each mock system's raw account payload to AccountPermissionSchema."""

from collections.abc import Mapping
from dataclasses import dataclass

from app.core.enums import SystemType
from app.schemas.account import AccountPermissionSchema

RawAccount = Mapping[str, str]


@dataclass(frozen=True)
class SystemAccountAdapter:
    """Maps one system's field names (e.g. GitHub `repo`/`role`) onto resource/permission, both ways."""

    system_type: SystemType
    resource_field: str
    permission_field: str

    def to_permission(self, raw_account: RawAccount) -> AccountPermissionSchema:
        return AccountPermissionSchema(
            system=self.system_type,
            resource=raw_account[self.resource_field],
            permission=raw_account[self.permission_field],
        )

    def to_permissions(self, raw_accounts: list[RawAccount]) -> frozenset[AccountPermissionSchema]:
        return frozenset(self.to_permission(raw) for raw in raw_accounts)

    def to_raw_account(self, permission: AccountPermissionSchema) -> dict[str, str]:
        if permission.system != self.system_type:
            raise ValueError(f"{permission.system} permission cannot be written to {self.system_type}")
        return {self.resource_field: permission.resource, self.permission_field: permission.permission}
