"""In-memory stand-in for the four external systems. Holds raw accounts in each system's own field names."""

from collections.abc import Sequence

from app.core.enums import SystemType
from app.services.provisioners.adapter import RawAccount


class MockSystemStore:
    def __init__(self) -> None:
        self._accounts: dict[tuple[SystemType, str], list[dict[str, str]]] = {}

    def list_raw_accounts(self, system_type: SystemType, employee_id: str) -> list[RawAccount]:
        return [dict(raw) for raw in self._accounts.get((system_type, employee_id), [])]

    def replace_raw_accounts(
        self, system_type: SystemType, employee_id: str, raw_accounts: Sequence[RawAccount]
    ) -> None:
        self._accounts[(system_type, employee_id)] = [dict(raw) for raw in raw_accounts]
