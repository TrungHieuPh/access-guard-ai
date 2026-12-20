from app.core.enums import ChangeAction, ImpactKind, RequestType, Severity, SystemType
from app.schemas.account import AccountPermissionSchema, PlannedChangeSchema
from app.services.rule_engine.blast_radius import ImpactedResource, build_blast_radius
from app.services.rule_engine.diff import compute_permission_diff
from app.services.rule_engine.role_baseline import (
    DRIFT_NOTE,
    HANDOVER_NOTE,
    annotate_planned_changes,
    resolve_target_permissions,
)
from app.services.rule_engine.sod import evaluate_sod_conflicts
from app.services.seed import ACCOUNTANT, FINANCE_MANAGER, HOLDINGS, HR_SPECIALIST, ROLE_BASELINES


def _erp(resource: str, permission: str) -> AccountPermissionSchema:
    return AccountPermissionSchema(system=SystemType.ERP, resource=resource, permission=permission)


CREATE_INVOICE = _erp("AP", "Create Vendor Invoice")
APPROVE_PAYMENT = _erp("AP", "Approve Payment")


def test_sod_001_blocks_invoice_creation_plus_payment_approval() -> None:
    violations = evaluate_sod_conflicts(frozenset({CREATE_INVOICE, APPROVE_PAYMENT}))

    assert [v.rule_id for v in violations] == ["SOD-001"]
    assert violations[0].severity is Severity.CRITICAL
    assert violations[0].is_blocking
    assert set(violations[0].conflicting) == {CREATE_INVOICE, APPROVE_PAYMENT}


def test_role_baselines_are_free_of_sod_conflicts() -> None:
    for job_role, baseline in ROLE_BASELINES.items():
        assert evaluate_sod_conflicts(baseline) == [], job_role


def test_sod_004_ignores_read_only_finance_permission() -> None:
    user_admin = _erp("Admin", "User Admin")

    assert evaluate_sod_conflicts(frozenset({user_admin, _erp("GL", "View Reports")})) == []
    assert [v.rule_id for v in evaluate_sod_conflicts(frozenset({user_admin, _erp("GL", "Post Journal")}))] == [
        "SOD-004"
    ]


def test_sod_002_detects_seeded_payroll_drift() -> None:
    assert [v.rule_id for v in evaluate_sod_conflicts(HOLDINGS["E005"])] == ["SOD-002"]


def test_single_permission_never_conflicts_with_itself() -> None:
    assert evaluate_sod_conflicts(frozenset({_erp("AP", "Post Invoice")})) == []


def test_offboarding_targets_nothing() -> None:
    current = ROLE_BASELINES[ACCOUNTANT]

    assert resolve_target_permissions(RequestType.OFFBOARDING, current, frozenset(), False) == frozenset()


def test_transfer_without_handover_targets_only_new_baseline() -> None:
    target = resolve_target_permissions(
        RequestType.INTERNAL_TRANSFER, ROLE_BASELINES[ACCOUNTANT], ROLE_BASELINES[FINANCE_MANAGER], False
    )

    assert target == ROLE_BASELINES[FINANCE_MANAGER]
    assert evaluate_sod_conflicts(target) == []


def test_transfer_with_handover_keeps_old_access_and_triggers_sod_001() -> None:
    target = resolve_target_permissions(
        RequestType.INTERNAL_TRANSFER, ROLE_BASELINES[ACCOUNTANT], ROLE_BASELINES[FINANCE_MANAGER], True
    )

    assert CREATE_INVOICE in target and APPROVE_PAYMENT in target
    assert [v.rule_id for v in evaluate_sod_conflicts(target)] == ["SOD-001"]


def test_annotations_mark_handover_keeps_and_drift_revokes() -> None:
    hr_baseline = ROLE_BASELINES[HR_SPECIALIST]
    payroll_run = _erp("Payroll", "Run/Edit")
    back_to_baseline = compute_permission_diff(HOLDINGS["E005"], hr_baseline)
    annotated = annotate_planned_changes(back_to_baseline, RequestType.INTERNAL_TRANSFER, hr_baseline, hr_baseline)
    notes = {change.permission: change.note for change in annotated}

    assert notes[payroll_run] == DRIFT_NOTE
    assert all(note is None for permission, note in notes.items() if permission != payroll_run)

    kept = [PlannedChangeSchema(permission=CREATE_INVOICE, action=ChangeAction.KEEP)]
    annotated_handover = annotate_planned_changes(
        kept, RequestType.INTERNAL_TRANSFER, ROLE_BASELINES[FINANCE_MANAGER], ROLE_BASELINES[ACCOUNTANT]
    )
    assert annotated_handover[0].note == HANDOVER_NOTE


def test_blast_radius_lists_only_assets_in_systems_with_a_revoke() -> None:
    erp_draft = ImpactedResource(SystemType.ERP, ImpactKind.ERP_DOCUMENT, "INV-1")
    jira_ticket = ImpactedResource(SystemType.JIRA, ImpactKind.TICKET, "FIN-112")
    changes = [
        PlannedChangeSchema(permission=CREATE_INVOICE, action=ChangeAction.REVOKE),
        PlannedChangeSchema(permission=APPROVE_PAYMENT, action=ChangeAction.ADD),
    ]

    assert build_blast_radius(changes, [erp_draft, jira_ticket]) == [erp_draft]
    assert build_blast_radius([changes[1]], [erp_draft, jira_ticket]) == []
