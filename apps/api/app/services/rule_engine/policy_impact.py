"""What a new version of the rules would change for the people and roles that exist today. Pure: no I/O, no AI."""

from collections.abc import Mapping

from app.core.enums import EmployeeStatus
from app.schemas.account import AccountPermissionSchema
from app.schemas.policy import AccessPolicy
from app.schemas.policy_version import (
    BaselineConflictSchema,
    PolicyFindingSchema,
    PolicyImpactSchema,
    PolicyViolationSchema,
)
from app.schemas.request import EmployeeSchema
from app.services.rule_engine.drift import DriftFinding, detect_access_drift
from app.services.rule_engine.sod import evaluate_sod_conflicts

type Holdings = Mapping[str, frozenset[AccountPermissionSchema]]


def _find_violations(
    policy: AccessPolicy, employees: list[EmployeeSchema], holdings: Holdings
) -> dict[tuple[str, str], PolicyViolationSchema]:
    """Terminated employees are left out: whatever they still hold is a ghost account, not a duty to separate."""
    violations: dict[tuple[str, str], PolicyViolationSchema] = {}
    for employee in employees:
        if employee.status is EmployeeStatus.TERMINATED:
            continue
        for violation in evaluate_sod_conflicts(holdings.get(employee.id, frozenset()), policy.sod_rules):
            violations[(employee.id, violation.rule_id)] = PolicyViolationSchema(
                employee_id=employee.id,
                employee_name=employee.full_name,
                rule_id=violation.rule_id,
                severity=violation.severity,
                title=violation.title,
            )
    return violations


def _find_drift(
    policy: AccessPolicy, employees: list[EmployeeSchema], holdings: Holdings
) -> dict[tuple[str, str, str], DriftFinding]:
    findings = detect_access_drift(employees, holdings, policy)
    return {(finding.employee_id, finding.system, finding.kind): finding for finding in findings}


def _find_baseline_conflicts(policy: AccessPolicy) -> list[BaselineConflictSchema]:
    return [
        BaselineConflictSchema(job_role=baseline.job_role, rule_id=violation.rule_id, severity=violation.severity)
        for baseline in policy.role_baselines
        if baseline.is_enabled
        for violation in evaluate_sod_conflicts(frozenset(baseline.permissions), policy.sod_rules)
    ]


def assess_policy_impact(
    active: AccessPolicy,
    proposed: AccessPolicy,
    employees: list[EmployeeSchema],
    holdings: Holdings,
    *,
    compared_with: int,
) -> PolicyImpactSchema:
    names = {employee.id: employee.full_name for employee in employees}
    violations_now = _find_violations(active, employees, holdings)
    violations_then = _find_violations(proposed, employees, holdings)
    drift_now = _find_drift(active, employees, holdings)
    drift_then = _find_drift(proposed, employees, holdings)

    def to_schema(finding: DriftFinding) -> PolicyFindingSchema:
        return PolicyFindingSchema(
            employee_id=finding.employee_id,
            employee_name=names[finding.employee_id],
            system=finding.system,
            kind=finding.kind,
            severity=finding.severity,
            detail=finding.detail,
        )

    return PolicyImpactSchema(
        compared_with=compared_with,
        new_violations=[item for key, item in violations_then.items() if key not in violations_now],
        resolved_violations=[item for key, item in violations_now.items() if key not in violations_then],
        new_findings=[to_schema(item) for key, item in drift_then.items() if key not in drift_now],
        changed_findings=[
            to_schema(item) for key, item in drift_then.items() if key in drift_now and item != drift_now[key]
        ],
        resolved_findings=[to_schema(item) for key, item in drift_now.items() if key not in drift_then],
        baseline_conflicts=_find_baseline_conflicts(proposed),
    )
