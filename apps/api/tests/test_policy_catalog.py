"""access-rules.yaml is the single source: it must be valid, strict, and agree with the policy documents."""

import re

import pytest
from pydantic import ValidationError

from app.core.enums import Severity, SystemType
from app.schemas.account import AccountPermissionSchema
from app.services.agent.text_matching import normalise_text
from app.services.ai.policy_loader import read_policy_text
from app.services.policy_catalog import ACCESS_RULES_FILE, get_seed_policy, parse_access_policy
from tests.helpers import find_seed_conflicts


def test_every_sod_rule_is_documented_and_vice_versa() -> None:
    documented = set(re.findall(r"SOD-\d{3}", read_policy_text("sod-rules.md")))

    assert {rule.rule_id for rule in get_seed_policy().sod_rules} == documented


def test_every_role_baseline_is_documented() -> None:
    document = read_policy_text("role-access.md")

    # The document words permissions for people ("Thành viên org" for Member), so only the roles are compared.
    documented = set(re.findall(r"^### [\d.]+ (.+?) / (.+?)\s*$", document, flags=re.MULTILINE))

    assert {(item.department, item.title) for item in get_seed_policy().role_baselines} == documented


def test_no_role_baseline_breaks_a_sod_rule() -> None:
    for baseline in get_seed_policy().role_baselines:
        assert find_seed_conflicts(frozenset(baseline.permissions)) == [], baseline.title


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("severity: CRITICAL", "severity: VERY_BAD"),
        ("{system: ERP, resources: [AP], permission: Approve Payment}", "{system: ERP, permission: Approve Payment}"),
        ("rule_id: SOD-002", "rule_id: SOD-001"),
        ("title: Tech Lead", "title: Software Engineer"),
        ("excluded_permissions:", "excluded_permission:"),
        ("- {system: GITHUB, permission: Owner}", "- {system: GITHUB}"),
    ],
)
def test_invalid_rules_are_refused(old: str, new: str) -> None:
    text = read_policy_text(ACCESS_RULES_FILE)
    assert old in text

    with pytest.raises(ValidationError):
        parse_access_policy(text.replace(old, new, 1))


def test_excluded_permissions_do_not_trigger_the_rule() -> None:
    user_admin = AccountPermissionSchema(system=SystemType.ERP, resource="Admin", permission="User Admin")
    view_reports = AccountPermissionSchema(system=SystemType.ERP, resource="GL", permission="View Reports")
    post_journal = AccountPermissionSchema(system=SystemType.ERP, resource="GL", permission="Post Journal")

    assert find_seed_conflicts(frozenset({user_admin, view_reports})) == []
    violations = find_seed_conflicts(frozenset({user_admin, post_journal}))
    assert [(item.rule_id, item.severity) for item in violations] == [("SOD-004", Severity.CRITICAL)]


def test_no_role_name_is_part_of_another_role_name() -> None:
    """The agent looks for whole phrases: a contained name would match two roles and force a question."""
    names = [
        (baseline.title, f" {normalise_text(name)} ")
        for baseline in get_seed_policy().role_baselines
        for name in (baseline.title, *baseline.aliases)
    ]

    overlaps = [(short, long) for title, short in names for other, long in names if title != other and short in long]
    assert overlaps == []


@pytest.mark.parametrize(
    ("old_title", "new_title", "expected"),
    [
        ("Accountant", "Finance Manager", ["SOD-001"]),
        ("HR Specialist", "Payroll Specialist", ["SOD-002"]),
        ("Accountant", "Procurement Officer", ["SOD-006"]),
        ("Procurement Officer", "Finance Manager", ["SOD-007"]),
        ("Procurement Officer", "Procurement Manager", ["SOD-008"]),
        ("General Ledger Specialist", "Financial Controller", ["SOD-009"]),
        ("Payroll Specialist", "Financial Controller", ["SOD-010"]),
        ("Software Engineer", "DevOps Engineer", ["SOD-011"]),
        ("Accountant", "Internal Auditor", ["SOD-012"]),
        ("Sales Executive", "Marketing Specialist", []),
    ],
)
def test_keeping_old_access_after_a_transfer_breaks_the_rule(
    old_title: str, new_title: str, expected: list[str]
) -> None:
    permissions = {baseline.title: frozenset(baseline.permissions) for baseline in get_seed_policy().role_baselines}

    violations = find_seed_conflicts(permissions[old_title] | permissions[new_title])

    assert [item.rule_id for item in violations] == expected
