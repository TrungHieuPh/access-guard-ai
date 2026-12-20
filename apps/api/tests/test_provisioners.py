import pytest

from app.core.enums import ChangeAction, SystemType
from app.schemas.account import AccountPermissionSchema
from app.services.commands.access_change import AccessChangeCommand
from app.services.provisioners.factory import ProvisionerFactory
from app.services.seed import HOLDINGS, build_seeded_system_store

EMPLOYEE_ID = "E003"


@pytest.fixture
def factory() -> ProvisionerFactory:
    return ProvisionerFactory(build_seeded_system_store())


@pytest.mark.parametrize("system_type", list(SystemType))
async def test_every_provisioner_grants_revokes_and_rolls_back_the_same_way(
    factory: ProvisionerFactory, system_type: SystemType
) -> None:
    provisioner = factory.create(system_type)
    snapshot = await provisioner.list_accounts(EMPLOYEE_ID)
    extra = AccountPermissionSchema(system=system_type, resource="Demo resource", permission="Demo permission")

    await provisioner.grant(EMPLOYEE_ID, extra)
    assert await provisioner.list_accounts(EMPLOYEE_ID) == snapshot | {extra}

    await provisioner.revoke(EMPLOYEE_ID, extra)
    assert await provisioner.list_accounts(EMPLOYEE_ID) == snapshot

    await provisioner.grant(EMPLOYEE_ID, extra)
    await provisioner.rollback(EMPLOYEE_ID, snapshot)
    assert await provisioner.list_accounts(EMPLOYEE_ID) == snapshot


async def test_adapters_normalise_seeded_raw_accounts(factory: ProvisionerFactory) -> None:
    held: set[AccountPermissionSchema] = set()
    for provisioner in factory.create_all():
        permissions = await provisioner.list_accounts(EMPLOYEE_ID)
        assert all(permission.system is provisioner.system_type for permission in permissions)
        held |= permissions

    assert held == HOLDINGS[EMPLOYEE_ID]


def test_factory_rejects_unregistered_system() -> None:
    with pytest.raises(ValueError, match="No provisioner registered"):
        ProvisionerFactory(build_seeded_system_store()).create("SLACK")  # type: ignore[arg-type]


async def test_command_dry_run_is_read_only_and_execute_then_rollback_restores(factory: ProvisionerFactory) -> None:
    provisioners = factory.create_all()
    command = AccessChangeCommand(EMPLOYEE_ID, frozenset(), provisioners)

    plan = await command.dry_run()
    assert {change.action for change in plan} == {ChangeAction.REVOKE}
    assert {change.permission for change in plan} == HOLDINGS[EMPLOYEE_ID]

    snapshot = await command.execute()
    for provisioner in provisioners:
        assert await provisioner.list_accounts(EMPLOYEE_ID) == frozenset()

    await command.rollback(snapshot)
    restored = {p for provisioner in provisioners for p in await provisioner.list_accounts(EMPLOYEE_ID)}
    assert restored == HOLDINGS[EMPLOYEE_ID]
