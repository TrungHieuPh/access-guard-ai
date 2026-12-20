"""Segregation-of-Duties checker: matches planned permissions against the rules of policies/sod-rules.md.

Deterministic and pure: the same permission set always yields the same violations. No AI, no I/O.
"""

from dataclasses import dataclass

from app.core.enums import Severity, SystemType
from app.schemas.account import AccountPermissionSchema


@dataclass(frozen=True)
class PermissionMatcher:
    """One side of a rule: a system, the resources it covers and (optionally) one exact permission."""

    system: SystemType
    resources: frozenset[str]
    permission: str | None = None
    excluded_permissions: frozenset[str] = frozenset()

    def matches(self, candidate: AccountPermissionSchema) -> bool:
        if candidate.system != self.system or candidate.resource not in self.resources:
            return False
        if candidate.permission in self.excluded_permissions:
            return False
        return self.permission is None or candidate.permission == self.permission


@dataclass(frozen=True)
class SodRule:
    rule_id: str
    severity: Severity
    title: str
    first: PermissionMatcher
    second: PermissionMatcher
    risk: str
    remediation: str


@dataclass(frozen=True)
class SodViolation:
    rule_id: str
    severity: Severity
    title: str
    conflicting: tuple[AccountPermissionSchema, AccountPermissionSchema]

    @property
    def is_blocking(self) -> bool:
        return self.severity is Severity.CRITICAL


def _one(system: SystemType, resource: str, permission: str | None = None) -> PermissionMatcher:
    return PermissionMatcher(system, frozenset({resource}), permission)


SOD_RULES: tuple[SodRule, ...] = (
    SodRule(
        rule_id="SOD-001",
        severity=Severity.CRITICAL,
        title="Tạo hóa đơn nhà cung cấp và duyệt thanh toán",
        first=_one(SystemType.ERP, "AP", "Create Vendor Invoice"),
        second=_one(SystemType.ERP, "AP", "Approve Payment"),
        risk="Một người có thể tự tạo hóa đơn nhà cung cấp giả rồi tự duyệt chi tiền mà không ai khác kiểm soát.",
        remediation="Thu hồi Create Vendor Invoice khi nhận Approve Payment; bàn giao hóa đơn nháp cho người khác.",
    ),
    SodRule(
        rule_id="SOD-002",
        severity=Severity.CRITICAL,
        title="Sửa hồ sơ nhân sự và chạy lương",
        first=_one(SystemType.ERP, "HR", "Employee Record Edit"),
        second=_one(SystemType.ERP, "Payroll", "Run/Edit"),
        risk="Có thể tạo nhân viên ma hoặc sửa mức lương rồi tự chạy bảng lương.",
        remediation="Thu hồi Payroll: Run/Edit; việc chạy lương thuộc bộ phận Finance.",
    ),
    SodRule(
        rule_id="SOD-003",
        severity=Severity.HIGH,
        title="Viết code và tự duyệt lên production",
        first=_one(SystemType.GITHUB, "Team engineering", "Write"),
        second=_one(SystemType.GITHUB, "Branch protection", "Bypass"),
        risk="Code chưa được người khác review có thể đi thẳng lên production.",
        remediation="Bỏ quyền bypass branch protection; yêu cầu tối thiểu 1 reviewer khác.",
    ),
    SodRule(
        rule_id="SOD-004",
        severity=Severity.CRITICAL,
        title="Quản trị người dùng ERP và quyền nghiệp vụ tài chính",
        first=_one(SystemType.ERP, "Admin", "User Admin"),
        second=PermissionMatcher(
            SystemType.ERP, frozenset({"AP", "GL"}), excluded_permissions=frozenset({"View Reports"})
        ),
        risk="Người quản trị có thể tự cấp thêm quyền tài chính cho mình rồi giao dịch.",
        remediation="Tách quyền User Admin và quyền nghiệp vụ tài chính cho hai người khác nhau.",
    ),
    SodRule(
        rule_id="SOD-005",
        severity=Severity.MEDIUM,
        title="Quản trị Workspace và dữ liệu HR mật",
        first=_one(SystemType.GOOGLE_WORKSPACE, "Admin Console", "Super Admin"),
        second=_one(SystemType.GOOGLE_WORKSPACE, "Shared Drive HR-Confidential"),
        risk="Tập trung quá nhiều quyền truy cập dữ liệu cá nhân nhạy cảm vào một người.",
        remediation="Cung cấp lý do nghiệp vụ hoặc bỏ một trong hai quyền.",
    ),
)

_RULES_BY_ID: dict[str, SodRule] = {rule.rule_id: rule for rule in SOD_RULES}


def find_sod_rule(rule_id: str) -> SodRule | None:
    return _RULES_BY_ID.get(rule_id)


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
    permissions_after: frozenset[AccountPermissionSchema],
    rules: tuple[SodRule, ...] = SOD_RULES,
) -> list[SodViolation]:
    """Returns one violation per rule whose two sides are both held after the change."""
    ordered_permissions = sorted(permissions_after, key=_sort_key)
    violations: list[SodViolation] = []
    for rule in rules:
        conflict = _find_conflict(rule, ordered_permissions)
        if conflict is not None:
            violations.append(SodViolation(rule.rule_id, rule.severity, rule.title, conflict))
    return violations
