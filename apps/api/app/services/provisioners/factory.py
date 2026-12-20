"""Factory pattern: SystemType -> provisioner instance. New systems register here; core code stays unchanged (OCP)."""

from collections.abc import Callable
from functools import partial

from app.core.enums import SystemType
from app.services.provisioners.base import BaseProvisioner
from app.services.provisioners.erp import ErpProvisioner
from app.services.provisioners.github import GitHubProvisioner
from app.services.provisioners.gws import GwsProvisioner
from app.services.provisioners.jira import JiraProvisioner
from app.services.provisioners.mock_base import InMemoryProvisioner
from app.services.provisioners.mock_store import MockSystemStore

ProvisionerBuilder = Callable[[], BaseProvisioner]

MOCK_PROVISIONER_CLASSES: tuple[type[InMemoryProvisioner], ...] = (
    GwsProvisioner,
    GitHubProvisioner,
    JiraProvisioner,
    ErpProvisioner,
)


class ProvisionerFactory:
    def __init__(self, store: MockSystemStore) -> None:
        self._registry: dict[SystemType, ProvisionerBuilder] = {}
        for provisioner_class in MOCK_PROVISIONER_CLASSES:
            self.register(provisioner_class.system_type, partial(provisioner_class, store))

    def register(self, system_type: SystemType, builder: ProvisionerBuilder) -> None:
        self._registry[system_type] = builder

    def create(self, system_type: SystemType) -> BaseProvisioner:
        builder = self._registry.get(system_type)
        if builder is None:
            raise ValueError(f"No provisioner registered for {system_type}")
        return builder()

    def create_all(self) -> list[BaseProvisioner]:
        return [self.create(system_type) for system_type in self._registry]
