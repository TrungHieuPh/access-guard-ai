"""Finds ghost accounts (active in a system, terminated in HR) and access drift (actual != role baseline)."""

from dataclasses import dataclass

from app.core.enums import DriftKind, SystemType


@dataclass(frozen=True)
class DriftFinding:
    employee_id: str
    system: SystemType
    kind: DriftKind
    detail: str


def detect_access_drift() -> list[DriftFinding]:
    raise NotImplementedError
