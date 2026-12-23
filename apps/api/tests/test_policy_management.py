"""Changing the access rules: draft -> impact -> approval by a second person -> in force without a restart."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import ServiceContainer, build_service_container, get_service_container
from app.core.enums import (
    AuditAction,
    EmployeeStatus,
    PolicyChangeKind,
    PolicyDocument,
    PolicyEvent,
    PolicyVersionStatus,
    RequestType,
    Role,
    Severity,
    SystemType,
)
from app.core.exceptions import (
    InvalidRequestError,
    InvalidStateTransitionError,
    PermissionDeniedError,
    PolicyStoreError,
    SodConflictBlockedError,
    StaleRevisionError,
)
from app.core.security import Actor
from app.main import app
from app.schemas.account import AccountPermissionSchema
from app.schemas.policy import AccessPolicy, HighRiskEntitlement, PermissionMatcher, RoleBaseline, SodRule
from app.schemas.policy_version import PolicyVersionSchema
from app.schemas.request import AccessRequestSchema, CreateRequestInput, EmployeeSchema
from app.services.ai.risk_explainer import TemplateRiskExplainer
from app.services.policy.documents import read_policy_document
from app.services.policy.state_machine import next_policy_status
from app.services.policy_catalog import get_seed_policy
from app.services.repositories.file_policy import POLICY_STORE_FILE, FilePolicyVersionRepository
from app.services.rule_engine.policy_changes import compare_policies, merge_restored_policy
from app.services.rule_engine.policy_impact import assess_policy_impact
from app.services.seed import EMPLOYEES, HOLDINGS, ROLE_BASELINES, SOFTWARE_ENGINEER
from tests.helpers import EVERYTHING
from tests.postgres import build_test_settings

OTHER_IT_ADMIN = Actor(user_id="U-IT-02", name="IT Admin 2", role=Role.IT_ADMIN)
NOTE = "Theo yêu cầu kiểm toán"


def _matcher_for(permission: AccountPermissionSchema) -> PermissionMatcher:
    return PermissionMatcher(
        system=permission.system, resources=(permission.resource,), permission=permission.permission
    )


def _engineer_rule() -> SodRule:
    """Two permissions every Software Engineer has, so the rule hits E003 and the role itself."""
    first, second = sorted(HOLDINGS["E003"], key=lambda item: (item.system, item.resource, item.permission))[:2]
    return SodRule(
        rule_id="SOD-900",
        severity=Severity.CRITICAL,
        title="Luật thử",
        first=_matcher_for(first),
        second=_matcher_for(second),
        risk="Rủi ro thử.",
        remediation="Bỏ một bên.",
    )


def _add_rule(policy: AccessPolicy, rule: SodRule) -> AccessPolicy:
    return policy.model_copy(update={"sod_rules": (*policy.sod_rules, rule)})


def _replace_engineer_role(policy: AccessPolicy, **changes: object) -> AccessPolicy:
    baselines = tuple(
        item.model_copy(update=changes) if item.job_role == SOFTWARE_ENGINEER else item
        for item in policy.role_baselines
    )
    return policy.model_copy(update={"role_baselines": baselines})


async def _submit_draft(container: ServiceContainer, policy: AccessPolicy, editor: Actor) -> PolicyVersionSchema:
    draft = await container.policy.save_draft(policy=policy, expected_revision=None, actor=editor)
    return await container.policy.submit(number=draft.number, expected_revision=draft.revision, note=NOTE, actor=editor)


async def _approve(container: ServiceContainer, pending: PolicyVersionSchema, reviewer: Actor) -> PolicyVersionSchema:
    return await container.policy.approve(
        number=pending.number, expected_revision=pending.revision, note=None, actor=reviewer
    )


async def _put_in_force(container: ServiceContainer, policy: AccessPolicy, editor: Actor, reviewer: Actor) -> None:
    await _approve(container, await _submit_draft(container, policy, editor), reviewer)


async def _create_pending_request(container: ServiceContainer, actor: Actor) -> AccessRequestSchema:
    request_input = CreateRequestInput(type=RequestType.ONBOARDING, employee_id="E001", to_role=SOFTWARE_ENGINEER)
    created = await container.facade.create_request(request_input, actor=actor)
    await container.facade.preview_dry_run(created.id, actor=actor)
    return await container.facade.submit_request(created.id, actor=actor)


@pytest.fixture
def stricter_policy() -> AccessPolicy:
    return _add_rule(get_seed_policy(), _engineer_rule())


# ---- pure logic ----------------------------------------------------------------------------
def test_only_a_pending_version_can_be_approved() -> None:
    approved = next_policy_status(PolicyVersionStatus.PENDING_APPROVAL, PolicyEvent.APPROVE)
    assert approved is PolicyVersionStatus.ACTIVE
    for status in set(PolicyVersionStatus) - {PolicyVersionStatus.PENDING_APPROVAL}:
        with pytest.raises(InvalidStateTransitionError):
            next_policy_status(status, PolicyEvent.APPROVE)


@pytest.mark.parametrize(
    "status", [PolicyVersionStatus.SUPERSEDED, PolicyVersionStatus.REJECTED, PolicyVersionStatus.DISCARDED]
)
def test_closed_versions_never_reopen(status: PolicyVersionStatus) -> None:
    for event in PolicyEvent:
        with pytest.raises(InvalidStateTransitionError):
            next_policy_status(status, event)


def test_compare_reports_disabled_updated_and_added_items() -> None:
    before = get_seed_policy()
    first_rule, second_rule, *other_rules = before.sod_rules
    rules = (
        first_rule.model_copy(update={"is_enabled": False}),
        second_rule.model_copy(update={"title": "Tên mới"}),
        *other_rules,
        _engineer_rule(),
    )

    disabled, updated, added = compare_policies(before, before.model_copy(update={"sod_rules": rules}))

    assert [disabled.kind, updated.kind, added.kind] == [
        PolicyChangeKind.DISABLED,
        PolicyChangeKind.UPDATED,
        PolicyChangeKind.ADDED,
    ]
    assert [(f.field, f.before, f.after) for f in updated.fields] == [("title", second_rule.title, "Tên mới")]
    assert {field.field for field in added.fields} >= {"severity", "first", "second", "risk", "remediation"}


def test_reordering_permissions_is_not_a_change() -> None:
    before = get_seed_policy()
    reordered = tuple(item.model_copy(update={"permissions": item.permissions[::-1]}) for item in before.role_baselines)

    assert compare_policies(before, before.model_copy(update={"role_baselines": reordered})) == ()


def test_roles_with_a_slash_in_the_name_do_not_hide_each_other() -> None:
    before = get_seed_policy()
    permissions = before.role_baselines[0].permissions
    added = (
        RoleBaseline(department="A/B", title="C", permissions=permissions),
        RoleBaseline(department="A", title="B/C", permissions=permissions),
    )

    changes = compare_policies(before, before.model_copy(update={"role_baselines": (*before.role_baselines, *added)}))

    assert len(changes) == len(added)


def test_restoring_switches_off_what_was_added_later(stricter_policy: AccessPolicy) -> None:
    old = get_seed_policy()

    restored = merge_restored_policy(old, stricter_policy)

    assert restored.sod_rules[:-1] == old.sod_rules
    assert restored.sod_rules[-1].rule_id == "SOD-900" and not restored.sod_rules[-1].is_enabled


def test_a_rule_with_two_identical_sides_is_refused() -> None:
    rule = _engineer_rule().model_dump()
    with pytest.raises(ValueError, match="could never apply"):
        SodRule.model_validate({**rule, "second": rule["first"]})


_LEGAL_MOVES: dict[tuple[PolicyVersionStatus, PolicyEvent], PolicyVersionStatus] = {
    (PolicyVersionStatus.DRAFT, PolicyEvent.EDIT): PolicyVersionStatus.DRAFT,
    (PolicyVersionStatus.DRAFT, PolicyEvent.SUBMIT): PolicyVersionStatus.PENDING_APPROVAL,
    (PolicyVersionStatus.DRAFT, PolicyEvent.DISCARD): PolicyVersionStatus.DISCARDED,
    (PolicyVersionStatus.PENDING_APPROVAL, PolicyEvent.WITHDRAW): PolicyVersionStatus.DRAFT,
    (PolicyVersionStatus.PENDING_APPROVAL, PolicyEvent.APPROVE): PolicyVersionStatus.ACTIVE,
    (PolicyVersionStatus.PENDING_APPROVAL, PolicyEvent.REJECT): PolicyVersionStatus.REJECTED,
    (PolicyVersionStatus.ACTIVE, PolicyEvent.SUPERSEDE): PolicyVersionStatus.SUPERSEDED,
}


@pytest.mark.parametrize("status", list(PolicyVersionStatus))
@pytest.mark.parametrize("event", list(PolicyEvent))
def test_every_status_and_event_pair_follows_the_workflow(status: PolicyVersionStatus, event: PolicyEvent) -> None:
    expected = _LEGAL_MOVES.get((status, event))
    if expected is None:
        with pytest.raises(InvalidStateTransitionError):
            next_policy_status(status, event)
    else:
        assert next_policy_status(status, event) is expected


def _engineers(*employee_ids: str, terminated: tuple[str, ...] = ()) -> list[EmployeeSchema]:
    people = [e for e in EMPLOYEES if e.id in employee_ids]
    return [e.model_copy(update={"status": EmployeeStatus.TERMINATED}) if e.id in terminated else e for e in people]


def test_impact_of_a_new_rule_skips_people_who_have_left(stricter_policy: AccessPolicy) -> None:
    employees = _engineers("E003", "E006", terminated=("E006",))
    baseline = ROLE_BASELINES[SOFTWARE_ENGINEER]
    holdings = {"E003": baseline, "E006": baseline}

    impact = assess_policy_impact(get_seed_policy(), stricter_policy, employees, holdings, compared_with=1)

    assert [(item.employee_id, item.rule_id) for item in impact.new_violations] == [("E003", "SOD-900")]
    assert impact.resolved_violations == []
    assert SOFTWARE_ENGINEER in [conflict.job_role for conflict in impact.baseline_conflicts]
    assert {(c.rule_id, c.severity) for c in impact.baseline_conflicts} == {("SOD-900", Severity.CRITICAL)}


def test_impact_of_dropping_a_rule_lists_what_it_resolves(stricter_policy: AccessPolicy) -> None:
    employees = _engineers("E003")
    holdings = {"E003": ROLE_BASELINES[SOFTWARE_ENGINEER]}

    impact = assess_policy_impact(stricter_policy, get_seed_policy(), employees, holdings, compared_with=2)

    assert [(item.employee_id, item.rule_id) for item in impact.resolved_violations] == [("E003", "SOD-900")]
    assert impact.new_violations == []
    assert impact.baseline_conflicts == []


def test_impact_reports_drift_that_changes_severity() -> None:
    seed = get_seed_policy()
    relaxed = seed.model_copy(
        update={
            "high_risk_entitlements": tuple(
                item.model_copy(update={"is_enabled": False}) for item in seed.high_risk_entitlements
            )
        }
    )
    github_admin = AccountPermissionSchema(
        system=SystemType.GITHUB, resource="acme/payments-service", permission="Admin"
    )
    holdings = {"E003": ROLE_BASELINES[SOFTWARE_ENGINEER] | {github_admin}}

    impact = assess_policy_impact(seed, relaxed, _engineers("E003"), holdings, compared_with=1)

    assert [(f.employee_id, f.system, f.severity) for f in impact.changed_findings] == [
        ("E003", SystemType.GITHUB, Severity.MEDIUM)
    ]
    assert (impact.new_findings, impact.resolved_findings) == ([], [])


# ---- workflow ------------------------------------------------------------------------------
async def test_a_draft_changes_nothing_until_a_second_person_approves(
    container: ServiceContainer, it_admin: Actor, hr_manager: Actor, stricter_policy: AccessPolicy
) -> None:
    pending = await _submit_draft(container, stricter_policy, it_admin)
    overview = await container.policy.get_overview(actor=it_admin)
    assert overview.active.number == 1 and not overview.can_review
    assert (await container.policy.get_overview(actor=hr_manager)).can_review
    with pytest.raises(PermissionDeniedError):
        await _approve(container, pending, it_admin)

    await _approve(container, pending, hr_manager)

    overview = await container.policy.get_overview(actor=it_admin)
    assert (overview.active.number, overview.open) == (2, None)
    assert (await container.policy.get_version(1)).status is PolicyVersionStatus.SUPERSEDED


async def test_hr_can_review_but_not_edit(container: ServiceContainer, hr_manager: Actor) -> None:
    with pytest.raises(PermissionDeniedError):
        await container.policy.save_draft(policy=get_seed_policy(), expected_revision=None, actor=hr_manager)

    denied = (await container.audit_logs.list_page(EVERYTHING)).items[0]
    assert denied.action == f"{AuditAction.SAVE_POLICY_DRAFT}_DENIED"
    assert denied.actor_role == Role.HR_MANAGER and "requires role IT_ADMIN" in denied.detail


async def test_everyone_who_touched_the_draft_is_excluded_from_approving(
    container: ServiceContainer, it_admin: Actor, stricter_policy: AccessPolicy
) -> None:
    service = container.policy
    draft = await service.save_draft(policy=stricter_policy, expected_revision=None, actor=OTHER_IT_ADMIN)
    edited = await service.save_draft(policy=stricter_policy, expected_revision=draft.revision, actor=it_admin)
    pending = await service.submit(number=edited.number, expected_revision=edited.revision, note=NOTE, actor=it_admin)

    with pytest.raises(PermissionDeniedError):
        await _approve(container, pending, OTHER_IT_ADMIN)


async def test_stale_revisions_are_refused(
    container: ServiceContainer, it_admin: Actor, hr_manager: Actor, stricter_policy: AccessPolicy
) -> None:
    pending = await _submit_draft(container, stricter_policy, it_admin)

    with pytest.raises(StaleRevisionError):
        await container.policy.save_draft(policy=stricter_policy, expected_revision=None, actor=OTHER_IT_ADMIN)
    with pytest.raises(StaleRevisionError):
        await container.policy.approve(
            number=pending.number, expected_revision=pending.revision - 1, note=None, actor=hr_manager
        )


async def test_a_pending_version_cannot_be_edited_until_withdrawn(
    container: ServiceContainer, it_admin: Actor, stricter_policy: AccessPolicy
) -> None:
    pending = await _submit_draft(container, stricter_policy, it_admin)
    with pytest.raises(InvalidStateTransitionError):
        await container.policy.save_draft(policy=stricter_policy, expected_revision=pending.revision, actor=it_admin)

    withdrawn = await container.policy.withdraw(
        number=pending.number, expected_revision=pending.revision, actor=it_admin
    )
    assert withdrawn.status is PolicyVersionStatus.DRAFT


async def test_rules_in_force_cannot_be_deleted_or_all_switched_off(
    container: ServiceContainer, it_admin: Actor
) -> None:
    seed = get_seed_policy()
    all_off = tuple(rule.model_copy(update={"is_enabled": False}) for rule in seed.sod_rules)

    for rules in (seed.sod_rules[1:], all_off):
        policy = seed.model_copy(update={"sod_rules": rules})
        with pytest.raises(InvalidRequestError):
            await container.policy.save_draft(policy=policy, expected_revision=None, actor=it_admin)


async def test_an_unchanged_draft_cannot_be_submitted(container: ServiceContainer, it_admin: Actor) -> None:
    with pytest.raises(InvalidRequestError):
        await _submit_draft(container, get_seed_policy(), it_admin)


async def test_impact_names_the_people_and_roles_hit_by_a_new_rule(
    container: ServiceContainer, it_admin: Actor, stricter_policy: AccessPolicy
) -> None:
    draft = await container.policy.save_draft(policy=stricter_policy, expected_revision=None, actor=it_admin)

    impact = await container.policy.preview_impact(draft.number)

    assert [(item.employee_id, item.rule_id) for item in impact.new_violations] == [
        ("E003", "SOD-900"),
        ("E006", "SOD-900"),
    ]
    assert SOFTWARE_ENGINEER in [conflict.job_role for conflict in impact.baseline_conflicts]


async def test_restoring_an_old_version_needs_approval_too(
    container: ServiceContainer, it_admin: Actor, hr_manager: Actor, stricter_policy: AccessPolicy
) -> None:
    await _put_in_force(container, stricter_policy, it_admin, hr_manager)

    restored = await container.policy.restore_version(number=1, actor=it_admin)

    assert (restored.number, restored.status, restored.restored_from) == (3, PolicyVersionStatus.DRAFT, 1)
    assert [change.kind for change in restored.changes] == [PolicyChangeKind.DISABLED]
    assert (await container.policy.get_overview(actor=it_admin)).active.number == 2


async def test_every_step_is_audited(
    container: ServiceContainer, it_admin: Actor, hr_manager: Actor, stricter_policy: AccessPolicy
) -> None:
    await _put_in_force(container, stricter_policy, it_admin, hr_manager)

    entries = [entry for entry in (await container.audit_logs.list_page(EVERYTHING)).items if "POLICY" in entry.action]
    assert [entry.action for entry in entries] == [
        AuditAction.APPROVE_POLICY,
        AuditAction.SUBMIT_POLICY,
        AuditAction.SAVE_POLICY_DRAFT,
    ]
    assert "SOD-900" in str(entries[0].model_dump())


# ---- effect on the rest of the system -------------------------------------------------------
async def test_a_new_rule_blocks_a_request_without_a_restart(
    container: ServiceContainer, it_admin: Actor, hr_manager: Actor, stricter_policy: AccessPolicy
) -> None:
    request = await _create_pending_request(container, hr_manager)
    await _put_in_force(container, stricter_policy, it_admin, hr_manager)

    with pytest.raises(SodConflictBlockedError):
        await container.facade.approve_and_execute(request.id, actor=it_admin)


async def test_a_plan_changed_by_new_rules_must_be_reviewed_again(
    container: ServiceContainer, it_admin: Actor, hr_manager: Actor
) -> None:
    """The role grew after the dry-run: executing would grant something the approver never saw."""
    request = await _create_pending_request(container, hr_manager)
    seed = get_seed_policy()
    engineer_permissions = await container.directory.get_role_baseline(SOFTWARE_ENGINEER)
    extra = AccountPermissionSchema(system=SystemType.JIRA, resource="Project NEW", permission="User")
    policy = _replace_engineer_role(seed, permissions=(*engineer_permissions, extra))
    await _put_in_force(container, policy, it_admin, hr_manager)

    with pytest.raises(StaleRevisionError):
        await container.facade.approve_and_execute(request.id, actor=it_admin)
    assert await container.facade.list_current_permissions("E001") == frozenset()


async def test_a_disabled_role_is_not_offered_but_still_checks_its_people(
    container: ServiceContainer, it_admin: Actor, hr_manager: Actor
) -> None:
    policy = _replace_engineer_role(get_seed_policy(), is_enabled=False)
    await _put_in_force(container, policy, it_admin, hr_manager)

    assert SOFTWARE_ENGINEER not in await container.directory.list_job_roles()
    assert await container.directory.get_role_baseline(SOFTWARE_ENGINEER)
    with pytest.raises(InvalidRequestError):
        await _create_pending_request(container, hr_manager)
    assert not [
        a for a in (await container.facade.list_alerts(EVERYTHING)).items if a.employee.id == "E003" and a.is_open
    ]


async def test_drift_alerts_follow_the_new_rules_at_once(
    container: ServiceContainer, it_admin: Actor, hr_manager: Actor
) -> None:
    async def read_severity() -> Severity:
        alerts = (await container.facade.list_alerts(EVERYTHING)).items
        return next(a.severity for a in alerts if a.employee.id == "E004" and a.system is SystemType.JIRA and a.is_open)

    assert await read_severity() is not Severity.CRITICAL
    seed = get_seed_policy()
    entitlement = HighRiskEntitlement(system=SystemType.JIRA, resource="Project ENG")
    policy = seed.model_copy(update={"high_risk_entitlements": (*seed.high_risk_entitlements, entitlement)})
    await _put_in_force(container, policy, it_admin, hr_manager)
    assert await read_severity() is Severity.CRITICAL


def test_the_agent_reads_enabled_rules_only() -> None:
    seed = get_seed_policy()
    disabled = seed.sod_rules[0].model_copy(update={"is_enabled": False})
    policy = seed.model_copy(update={"sod_rules": (disabled, *seed.sod_rules[1:], _engineer_rule())})

    document = read_policy_document(PolicyDocument.SOD_RULES, policy)

    assert "SOD-900" in document and disabled.rule_id not in document


# ---- storage -------------------------------------------------------------------------------
async def test_approved_rules_survive_a_restart(
    container: ServiceContainer, tmp_path: Path, it_admin: Actor, hr_manager: Actor, stricter_policy: AccessPolicy
) -> None:
    await _put_in_force(container, stricter_policy, it_admin, hr_manager)

    restarted = build_service_container(TemplateRiskExplainer(), build_test_settings(tmp_path))
    await restarted.start()

    active = (await restarted.policy.get_overview(actor=it_admin)).active
    await restarted.stop()
    assert active.number == 2
    assert active.policy.sod_rules[-1].rule_id == "SOD-900"


@pytest.mark.parametrize("content", ["{not json", '{"versions": []}'])
def test_a_damaged_store_stops_the_api(tmp_path: Path, content: str) -> None:
    (tmp_path / POLICY_STORE_FILE).write_text(content, encoding="utf-8")
    with pytest.raises(PolicyStoreError):
        FilePolicyVersionRepository(tmp_path, get_seed_policy())


# ---- HTTP ----------------------------------------------------------------------------------
@pytest.fixture
def client(container: ServiceContainer) -> Iterator[TestClient]:
    app.dependency_overrides[get_service_container] = lambda: container
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _headers(client: TestClient, role: Role) -> dict[str, str]:
    return {"Authorization": f"Bearer {client.post('/auth/login', json={'role': role}).json()['token']}"}


def test_policy_api_from_draft_to_approval(client: TestClient) -> None:
    it_headers, hr_headers = _headers(client, Role.IT_ADMIN), _headers(client, Role.HR_MANAGER)
    policy = client.get("/policy", headers=it_headers).json()["active"]["policy"]
    policy["sod_rules"][0]["title"] = "Tên mới"
    body = {"policy": policy, "expected_revision": None}

    assert client.put("/policy/draft", json=body).status_code in (401, 403)
    assert client.put("/policy/draft", json=body, headers=hr_headers).status_code == 403
    draft = client.put("/policy/draft", json=body, headers=it_headers).json()
    base = f"/policy/versions/{draft['number']}"
    assert client.get(f"{base}/impact", headers=hr_headers).status_code == 200
    submission = {"expected_revision": draft["revision"], "note": NOTE}
    pending = client.post(f"{base}/submit", json=submission, headers=it_headers).json()
    decision = {"expected_revision": pending["revision"]}
    assert client.post(f"{base}/approve", json=decision, headers=it_headers).status_code == 403
    assert client.post(f"{base}/approve", json={"expected_revision": 1}, headers=hr_headers).status_code == 409
    assert client.post(f"{base}/approve", json=decision, headers=hr_headers).json()["status"] == "ACTIVE"
    assert [v["number"] for v in client.get("/policy/versions", headers=hr_headers).json()["items"]] == [2, 1]


def test_policy_api_refuses_invalid_rules(client: TestClient) -> None:
    headers = _headers(client, Role.IT_ADMIN)
    policy = client.get("/policy", headers=headers).json()["active"]["policy"]
    policy["sod_rules"][1]["rule_id"] = policy["sod_rules"][0]["rule_id"]

    assert client.put("/policy/draft", json={"policy": policy}, headers=headers).status_code == 422
