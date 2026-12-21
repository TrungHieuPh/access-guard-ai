"""Finds ghost accounts (active in a system, terminated in HR) and access drift (actual != role baseline).

Deterministic and pure: same directory + holdings always yield the same findings. No AI, no I/O.
Severity follows the high-risk entitlements and the SoD rules of the given policy.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from app.core.enums import DriftKind, EmployeeStatus, Severity, SystemType
from app.schemas.account import AccountPermissionSchema
from app.schemas.policy import AccessPolicy
from app.schemas.request import EmployeeSchema, JobRoleSchema
from app.services.rule_engine.sod import SodViolation, evaluate_sod_conflicts

PermissionSet = frozenset[AccountPermissionSchema]

_SEVERITY_RANK: dict[Severity, int] = {
    Severity.LOW: 0,
    Severity.MEDIUM: 1,
    Severity.HIGH: 2,
    Severity.CRITICAL: 3,
}


@dataclass(frozen=True)
class DriftFinding:
    employee_id: str
    system: SystemType
    kind: DriftKind
    severity: Severity
    detail: str


def _has_high_risk(permissions: PermissionSet, policy: AccessPolicy) -> bool:
    entitlements = [entitlement for entitlement in policy.high_risk_entitlements if entitlement.is_enabled]
    return any(entitlement.matches(permission) for entitlement in entitlements for permission in permissions)


def _describe(permissions: Iterable[AccountPermissionSchema]) -> str:
    return ", ".join(sorted(f"{p.resource}: {p.permission}" for p in permissions))


def _group_by_system(permissions: Iterable[AccountPermissionSchema]) -> dict[SystemType, PermissionSet]:
    grouped: dict[SystemType, set[AccountPermissionSchema]] = {}
    for permission in permissions:
        grouped.setdefault(permission.system, set()).add(permission)
    return {system: frozenset(items) for system, items in sorted(grouped.items())}


def _find_ghost_accounts(employee: EmployeeSchema, held: PermissionSet, policy: AccessPolicy) -> list[DriftFinding]:
    findings: list[DriftFinding] = []
    for system, permissions in _group_by_system(held).items():
        detail = f"Đã nghỉ việc nhưng tài khoản vẫn còn quyền: {_describe(permissions)}."
        severity = Severity.CRITICAL if _has_high_risk(permissions, policy) else Severity.HIGH
        findings.append(DriftFinding(employee.id, system, DriftKind.GHOST_ACCOUNT, severity, detail))
    return findings


def _excess_severity(excess: PermissionSet, violations: list[SodViolation], policy: AccessPolicy) -> Severity:
    if violations:
        return max((violation.severity for violation in violations), key=_SEVERITY_RANK.__getitem__)
    return Severity.HIGH if _has_high_risk(excess, policy) else Severity.MEDIUM


def _describe_excess(job_role: JobRoleSchema, excess: PermissionSet, violations: list[SodViolation]) -> str:
    detail = f"Có quyền ngoài baseline {job_role.department}/{job_role.title}: {_describe(excess)}."
    for violation in violations:
        other = next((p for p in violation.conflicting if p not in excess), violation.conflicting[1])
        detail += f" Gây xung đột {violation.rule_id} với {other.resource}: {other.permission}."
    return detail


def _find_excess_access(
    employee: EmployeeSchema, held: PermissionSet, baseline: PermissionSet, policy: AccessPolicy
) -> list[DriftFinding]:
    all_violations = evaluate_sod_conflicts(held, policy.sod_rules)
    findings: list[DriftFinding] = []
    for system, excess in _group_by_system(held - baseline).items():
        # Only conflicts that this system's excess causes; a conflict fully inside the baseline is not drift.
        violations = [v for v in all_violations if any(p in excess for p in v.conflicting)]
        severity = _excess_severity(excess, violations, policy)
        detail = _describe_excess(employee.job_role, excess, violations)
        findings.append(DriftFinding(employee.id, system, DriftKind.EXCESS_ACCESS, severity, detail))
    return findings


def detect_access_drift(
    employees: Iterable[EmployeeSchema],
    holdings: Mapping[str, PermissionSet],
    policy: AccessPolicy,
) -> list[DriftFinding]:
    """One finding per (employee, system, kind). A role without a baseline counts as an empty baseline."""
    role_baselines = policy.permissions_by_role()
    findings: list[DriftFinding] = []
    for employee in employees:
        held = holdings.get(employee.id, frozenset())
        if employee.status is EmployeeStatus.TERMINATED:
            findings.extend(_find_ghost_accounts(employee, held, policy))
            continue
        baseline = role_baselines.get(employee.job_role, frozenset())
        findings.extend(_find_excess_access(employee, held, baseline, policy))
    return findings
