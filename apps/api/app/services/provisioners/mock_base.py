"""Shared behaviour of the four mock provisioners: read and mutate the in-memory store through the adapter."""

from app.schemas.account import AccountPermissionSchema
from app.services.provisioners.base import BaseProvisioner
from app.services.provisioners.mock_store import MockSystemStore


class InMemoryProvisioner(BaseProvisioner):
    def __init__(self, store: MockSystemStore) -> None:
        self._store = store

    async def list_accounts(self, employee_id: str) -> frozenset[AccountPermissionSchema]:
        return self.adapter.to_permissions(self._store.list_raw_accounts(self.system_type, employee_id))

    async def grant(self, employee_id: str, permission: AccountPermissionSchema) -> None:
        current = await self.list_accounts(employee_id)
        self._write(employee_id, current | {permission})

    async def revoke(self, employee_id: str, permission: AccountPermissionSchema) -> None:
        current = await self.list_accounts(employee_id)
        self._write(employee_id, current - {permission})

    async def rollback(self, employee_id: str, snapshot: frozenset[AccountPermissionSchema]) -> None:
        self._write(employee_id, snapshot)

    def _write(self, employee_id: str, permissions: frozenset[AccountPermissionSchema]) -> None:
        ordered = sorted(permissions, key=lambda p: (p.resource, p.permission))
        raw_accounts = [self.adapter.to_raw_account(permission) for permission in ordered]
        self._store.replace_raw_accounts(self.system_type, employee_id, raw_accounts)
