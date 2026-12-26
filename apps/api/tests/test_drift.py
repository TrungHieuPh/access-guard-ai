from fastapi.testclient import TestClient

from app.api.deps import ServiceContainer, get_service_container
from app.core.enums import (
    AlertStatus,
    DriftKind,
    EmployeeStatus,
    RequestStatus,
    RequestType,
    Role,
    Severity,
    SystemType,
)
from app.core.security import Actor
from app.main import app
from app.schemas.account import AccountPermissionSchema
from app.schemas.alert import DriftAlertSchema
from app.schemas.policy import AccessPolicy, PermissionMatcher, SodRule
from app.schemas.request import EmployeeSchema
from app.services.policy_catalog import get_seed_policy
from app.services.rule_engine.drift import detect_access_drift
from app.services.seed import ACCOUNTANT, EMPLOYEES, HOLDINGS, HR_SPECIALIST, ROLE_BASELINES, SOFTWARE_ENGINEER
from tests.helpers import EVERYTHING

GITHUB_ADMIN = AccountPermissionSchema(system=SystemType.GITHUB, resource="acme/payments-service", permission="Admin")
JIRA_USER = AccountPermissionSchema(system=SystemType.JIRA, resource="Project FIN", permission="User")
PAYROLL_RUN = AccountPermissionSchema(system=SystemType.ERP, resource="Payroll", permission="Run/Edit")
APPROVE_PAYMENT = AccountPermissionSchema(system=SystemType.ERP, resource="AP", permission="Approve Payment")


def _employee(employee_id: str, status: EmployeeStatus = EmployeeStatus.ACTIVE) -> EmployeeSchema:
    return next(e for e in EMPLOYEES if e.id == employee_id).model_copy(update={"status": status})


def _with_rule_inside_engineer_baseline(policy: AccessPolicy) -> AccessPolicy:
    """A SoD rule both of whose sides every Software Engineer already gets from the role."""
    first, second = sorted(ROLE_BASELINES[SOFTWARE_ENGINEER], key=lambda p: (p.system, p.resource, p.permission))[:2]
    rule = SodRule(
        rule_id="SOD-901",
        severity=Severity.CRITICAL,
        title="Luật thử trong baseline",
        first=PermissionMatcher(system=first.system, resources=(first.resource,), permission=first.permission),
        second=PermissionMatcher(system=second.system, resources=(second.resource,), permission=second.permission),
        risk="Rủi ro thử.",
        remediation="Sửa baseline.",
    )
    return policy.model_copy(update={"sod_rules": (*policy.sod_rules, rule)})


async def _alert_by(container: ServiceContainer, employee_id: str, system: SystemType) -> DriftAlertSchema:
    alerts = (await container.facade.list_alerts(EVERYTHING)).items
    return next(a for a in alerts if a.employee.id == employee_id and a.system is system and a.is_open)


# ---- pure rule engine -------------------------------------------------------
def test_seed_has_two_ghost_accounts_and_one_payroll_drift() -> None:
    findings = detect_access_drift(EMPLOYEES, HOLDINGS, get_seed_policy())

    summary = {(f.employee_id, f.system, f.kind, f.severity) for f in findings}
    assert summary == {
        ("E004", SystemType.GITHUB, DriftKind.GHOST_ACCOUNT, Severity.HIGH),
        ("E004", SystemType.JIRA, DriftKind.GHOST_ACCOUNT, Severity.HIGH),
        ("E005", SystemType.ERP, DriftKind.EXCESS_ACCESS, Severity.CRITICAL),
    }
    payroll = next(f for f in findings if f.employee_id == "E005")
    assert "Payroll: Run/Edit" in payroll.detail
    assert "SOD-002" in payroll.detail


def test_ghost_account_with_high_risk_permission_is_critical() -> None:
    terminated = _employee("E003", EmployeeStatus.TERMINATED)

    findings = detect_access_drift([terminated], {"E003": frozenset({GITHUB_ADMIN})}, get_seed_policy())

    assert [(f.kind, f.severity) for f in findings] == [(DriftKind.GHOST_ACCOUNT, Severity.CRITICAL)]


def test_terminated_employee_without_accounts_is_not_a_ghost() -> None:
    terminated = _employee("E003", EmployeeStatus.TERMINATED)

    assert detect_access_drift([terminated], {"E003": frozenset()}, get_seed_policy()) == []


def test_excess_access_severity_without_sod_conflict() -> None:
    engineer = _employee("E003")
    baseline = ROLE_BASELINES[SOFTWARE_ENGINEER]

    low_risk = detect_access_drift([engineer], {"E003": baseline | {JIRA_USER}}, get_seed_policy())
    high_risk = detect_access_drift([engineer], {"E003": baseline | {GITHUB_ADMIN}}, get_seed_policy())

    assert [f.severity for f in low_risk] == [Severity.MEDIUM]
    assert [f.severity for f in high_risk] == [Severity.HIGH]


def test_holding_exactly_the_baseline_is_not_drift() -> None:
    hr_specialist = _employee("E005")

    holdings = {"E005": ROLE_BASELINES[HR_SPECIALIST]}

    assert detect_access_drift([hr_specialist], holdings, get_seed_policy()) == []


def test_excess_access_that_completes_a_sod_pair_takes_the_rule_severity() -> None:
    accountant = _employee("E002")
    holdings = {"E002": ROLE_BASELINES[ACCOUNTANT] | {APPROVE_PAYMENT}}

    findings = detect_access_drift([accountant], holdings, get_seed_policy())

    assert [(f.system, f.kind, f.severity) for f in findings] == [
        (SystemType.ERP, DriftKind.EXCESS_ACCESS, Severity.CRITICAL)
    ]
    assert "SOD-001" in findings[0].detail
    assert "Create Vendor Invoice" in findings[0].detail  # names the baseline side it collides with


def test_a_sod_conflict_inside_the_baseline_is_not_drift() -> None:
    engineer = _employee("E003")
    policy = _with_rule_inside_engineer_baseline(get_seed_policy())
    baseline = ROLE_BASELINES[SOFTWARE_ENGINEER]

    assert detect_access_drift([engineer], {"E003": baseline}, policy) == []
    unrelated = detect_access_drift([engineer], {"E003": baseline | {JIRA_USER}}, policy)
    assert [(f.system, f.severity) for f in unrelated] == [(SystemType.JIRA, Severity.MEDIUM)]
    assert "SOD-901" not in unrelated[0].detail


def test_excess_in_two_systems_gives_one_finding_per_system() -> None:
    engineer = _employee("E003")
    holdings = {"E003": ROLE_BASELINES[SOFTWARE_ENGINEER] | {GITHUB_ADMIN, JIRA_USER}}

    findings = detect_access_drift([engineer], holdings, get_seed_policy())

    assert [(f.system, f.severity) for f in findings] == [
        (SystemType.GITHUB, Severity.HIGH),
        (SystemType.JIRA, Severity.MEDIUM),
    ]


def test_a_role_without_a_baseline_makes_everything_excess() -> None:
    unknown_role = _employee("E003").model_copy(update={"title": "Vai trò chưa có baseline"})

    findings = detect_access_drift([unknown_role], {"E003": HOLDINGS["E003"]}, get_seed_policy())

    assert {f.kind for f in findings} == {DriftKind.EXCESS_ACCESS}
    assert {f.system for f in findings} == {p.system for p in HOLDINGS["E003"]}


def test_a_disabled_high_risk_entitlement_no_longer_raises_severity() -> None:
    engineer = _employee("E003")
    seed = get_seed_policy()
    relaxed = seed.model_copy(
        update={
            "high_risk_entitlements": tuple(
                item.model_copy(update={"is_enabled": False}) for item in seed.high_risk_entitlements
            )
        }
    )
    holdings = {"E003": ROLE_BASELINES[SOFTWARE_ENGINEER] | {GITHUB_ADMIN}}

    assert [f.severity for f in detect_access_drift([engineer], holdings, relaxed)] == [Severity.MEDIUM]


# ---- facade: alert lifecycle -----------------------------------------------
async def test_startup_scan_opens_alerts_and_is_audited(container: ServiceContainer) -> None:
    alerts = (await container.facade.list_alerts(EVERYTHING)).items

    assert [a.id for a in alerts] == ["ALT-01", "ALT-02", "ALT-03"]
    assert all(a.status is AlertStatus.OPEN for a in alerts)
    logs = (await container.audit_logs.list_page(EVERYTHING)).items
    assert [entry.action for entry in logs] == ["DRIFT_SCAN"]
    assert logs[0].actor_role == "SYSTEM"


async def test_rescan_without_changes_writes_no_audit_entry(container: ServiceContainer) -> None:
    await container.facade.scan_drift()

    assert (await container.audit_logs.list_page(EVERYTHING)).total == 1


async def test_remediating_a_ghost_account_offboards_and_resolves_both_alerts(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    facade = container.facade
    github_alert = await _alert_by(container, "E004", SystemType.GITHUB)

    request = await facade.remediate_alert(github_alert.id, actor=hr_manager)

    assert request.type is RequestType.OFFBOARDING
    assert request.status is RequestStatus.DRAFT
    ghost_alerts = [a for a in (await facade.list_alerts(EVERYTHING)).items if a.employee.id == "E004"]
    assert {(a.status, a.remediation_request_id) for a in ghost_alerts} == {(AlertStatus.REMEDIATING, request.id)}
    assert (await facade.remediate_alert(github_alert.id, actor=hr_manager)).id == request.id  # idempotent

    await facade.preview_dry_run(request.id, actor=hr_manager)
    await facade.submit_request(request.id, actor=hr_manager)
    await facade.approve_and_execute(request.id, actor=it_admin)

    ghost_alerts = [a for a in (await facade.list_alerts(EVERYTHING)).items if a.employee.id == "E004"]
    assert {a.status for a in ghost_alerts} == {AlertStatus.RESOLVED}


async def test_rollback_of_a_remediation_reopens_the_drift(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    facade = container.facade
    payroll_alert = await _alert_by(container, "E005", SystemType.ERP)
    request = await facade.remediate_alert(payroll_alert.id, actor=hr_manager)
    assert request.type is RequestType.INTERNAL_TRANSFER
    assert request.to_role == HR_SPECIALIST

    previewed = await facade.preview_dry_run(request.id, actor=hr_manager)
    assert previewed.dry_run is not None
    revoked = [(d.resource, d.permission) for d in previewed.dry_run.diff if d.action == "REVOKE"]
    assert revoked == [(PAYROLL_RUN.resource, PAYROLL_RUN.permission)]
    await facade.submit_request(request.id, actor=hr_manager)
    await facade.approve_and_execute(request.id, actor=it_admin)
    await facade.rollback_request(request.id, actor=it_admin)

    reopened = await _alert_by(container, "E005", SystemType.ERP)
    assert reopened.id != payroll_alert.id
    assert reopened.status is AlertStatus.OPEN


async def test_rejecting_a_remediation_reopens_its_alerts(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    facade = container.facade
    alert = await _alert_by(container, "E005", SystemType.ERP)
    request = await facade.remediate_alert(alert.id, actor=hr_manager)
    await facade.preview_dry_run(request.id, actor=hr_manager)
    await facade.submit_request(request.id, actor=hr_manager)

    await facade.reject_request(request.id, actor=it_admin)

    released = await _alert_by(container, "E005", SystemType.ERP)
    assert (released.status, released.remediation_request_id) == (AlertStatus.OPEN, None)


# ---- HTTP contract ----------------------------------------------------------
def test_alerts_over_http_match_the_frontend_contract(container: ServiceContainer) -> None:
    app.dependency_overrides[get_service_container] = lambda: container
    try:
        with TestClient(app) as client:
            token = client.post("/auth/login", json={"role": Role.HR_MANAGER}).json()["token"]
            headers = {"Authorization": f"Bearer {token}"}

            alerts = client.get("/alerts", headers=headers).json()["items"]
            created = client.post(f"/alerts/{alerts[0]['id']}/remediate", headers=headers)
            missing = client.post("/alerts/ALT-99/remediate", headers=headers)
            unauthenticated = client.get("/alerts")
    finally:
        app.dependency_overrides.clear()

    assert set(alerts[0]) == {
        "id",
        "kind",
        "severity",
        "employee",
        "system",
        "detail",
        "detected_at",
        "status",
        "remediation_request_id",
    }
    assert created.status_code == 201
    assert created.json()["status"] == "DRAFT"
    assert missing.status_code == 404
    assert unauthenticated.status_code in (401, 403)
