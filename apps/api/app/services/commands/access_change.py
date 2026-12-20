"""Concrete command: move one employee's permissions to a target set across all provisioners."""

from app.core.enums import ChangeAction
from app.schemas.account import AccountPermissionSchema, PlannedChangeSchema
from app.services.commands.base import PermissionSnapshot, ProvisioningCommand
from app.services.provisioners.base import BaseProvisioner


class AccessChangeCommand(ProvisioningCommand):
    def __init__(
        self,
        employee_id: str,
        target_permissions: frozenset[AccountPermissionSchema],
        provisioners: list[BaseProvisioner],
    ) -> None:
        self._employee_id = employee_id
        self._target_permissions = target_permissions
        self._provisioners = provisioners

    def _target_for(self, provisioner: BaseProvisioner) -> frozenset[AccountPermissionSchema]:
        return frozenset(p for p in self._target_permissions if p.system is provisioner.system_type)

    async def dry_run(self) -> list[PlannedChangeSchema]:
        plan: list[PlannedChangeSchema] = []
        for provisioner in self._provisioners:
            plan.extend(await provisioner.get_diff(self._employee_id, self._target_for(provisioner)))
        return plan

    async def execute(self) -> PermissionSnapshot:
        snapshot: PermissionSnapshot = {}
        for provisioner in self._provisioners:
            snapshot[provisioner.system_type] = await provisioner.list_accounts(self._employee_id)
            await self._apply_changes(provisioner)
        return snapshot

    async def _apply_changes(self, provisioner: BaseProvisioner) -> None:
        for change in await provisioner.get_diff(self._employee_id, self._target_for(provisioner)):
            if change.action is ChangeAction.ADD:
                await provisioner.grant(self._employee_id, change.permission)
            elif change.action is ChangeAction.REVOKE:
                await provisioner.revoke(self._employee_id, change.permission)

    async def rollback(self, snapshot: PermissionSnapshot) -> None:
        for provisioner in self._provisioners:
            await provisioner.rollback(self._employee_id, snapshot.get(provisioner.system_type, frozenset()))
