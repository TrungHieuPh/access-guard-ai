"""Segregation-of-Duties checker: matches planned permissions against the enabled SoD rules.

Deterministic and pure: the same permission set always yields the same violations. No AI, no I/O.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from app.core.enums import Severity
from app.schemas.account import AccountPermissionSchema
from app.schemas.policy import SodRule


@dataclass(frozen=True)
class SodViolation:
    rule_id: str
    severity: Severity
    title: str
    conflicting: tuple[AccountPermissionSchema, AccountPermissionSchema]
    risk: str
    remediation: str

    @property
    def is_blocking(self) -> bool:
        return self.severity is Severity.CRITICAL


def _sort_key(permission: AccountPermissionSchema) -> tuple[str, str, str]:
    return (permission.system.value, permission.resource, permission.permission)


def _find_conflict(
    rule: SodRule, ordered_permissions: list[AccountPermissionSchema]
) -> tuple[AccountPermissionSchema, AccountPermissionSchema] | None:
    first = next((p for p in ordered_permissions if rule.first.matches(p)), None)
    if first is None:
        return None
    second = next((p for p in ordered_permissions if p != first and rule.second.matches(p)), None)
    return (first, second) if second is not None else None


def evaluate_sod_conflicts(
    permissions_after: frozenset[AccountPermissionSchema], rules: Iterable[SodRule]
) -> list[SodViolation]:
    """Returns one violation per enabled rule whose two sides are both held after the change."""
    ordered_permissions = sorted(permissions_after, key=_sort_key)
    violations: list[SodViolation] = []
    for rule in rules:
        conflict = _find_conflict(rule, ordered_permissions) if rule.is_enabled else None
        if conflict is not None:
            violations.append(
                SodViolation(rule.rule_id, rule.severity, rule.title, conflict, rule.risk, rule.remediation)
            )
    return violations
