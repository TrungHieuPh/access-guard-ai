"""Changes the access rules in the open: draft -> impact preview -> approval by a second person -> in force.

There is at most one open version (draft or waiting for approval), so a draft is always based on the rules in force.
Rules are switched off, never deleted, and closed versions stay readable. No AI takes part in any of this.
"""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from app.core.decorators import audited_admin_action
from app.core.enums import AuditAction, PolicyChangeKind, PolicyEvent, PolicyVersionStatus, Role
from app.core.exceptions import InvalidRequestError, PermissionDeniedError, StaleRevisionError
from app.core.security import Actor
from app.schemas.account import AccountPermissionSchema
from app.schemas.page import Page, PageQuery
from app.schemas.policy import AccessPolicy
from app.schemas.policy_version import (
    PolicyImpactSchema,
    PolicyOverviewSchema,
    PolicyVersionSchema,
    PolicyVersionSummarySchema,
)
from app.services.events.publisher import AuditEventPublisher
from app.services.policy.state_machine import OPEN_STATUSES, next_policy_status
from app.services.repositories import DirectoryReader, PolicyVersionRepository
from app.services.repositories.paging import IndexedRow, index_row, paginate
from app.services.rule_engine.policy_changes import compare_policies, merge_restored_policy
from app.services.rule_engine.policy_impact import assess_policy_impact

REVIEWER_ROLES = frozenset({Role.HR_MANAGER, Role.IT_ADMIN})
FIRST_REVISION = 1

_CHANGE_VERBS: dict[PolicyChangeKind, str] = {
    PolicyChangeKind.ADDED: "thêm",
    PolicyChangeKind.UPDATED: "sửa",
    PolicyChangeKind.ENABLED: "bật",
    PolicyChangeKind.DISABLED: "tắt",
    PolicyChangeKind.REMOVED: "bỏ",
}


def _describe_version(version: PolicyVersionSchema) -> str:
    changes = "; ".join(f"{_CHANGE_VERBS[change.kind]} {change.label}" for change in version.changes)
    note = version.review_note or version.change_note
    return f"Phiên bản {version.number}: {changes or 'không có thay đổi'}" + (f". Ghi chú: {note}" if note else "")


def _index_version(version: PolicyVersionSchema) -> IndexedRow[PolicyVersionSummarySchema]:
    """Found by number, by what changed, and by who wrote, submitted or reviewed it."""
    people = (version.created_by, version.submitted_by, version.reviewed_by)
    return index_row(version.to_summary(), _describe_version(version), version.change_note, *people)


def check_proposed_policy(active: AccessPolicy, proposed: AccessPolicy) -> None:
    """Raises InvalidRequestError. Field formats are already checked by the schema."""
    removed = [c.label for c in compare_policies(active, proposed) if c.kind is PolicyChangeKind.REMOVED]
    if removed:
        raise InvalidRequestError(f"Luật đang có hiệu lực chỉ được tắt, không được xóa: {'; '.join(removed)}.")
    if not any(rule.is_enabled for rule in proposed.sod_rules):
        raise InvalidRequestError("Phải còn ít nhất một luật SoD đang bật.")
    if not any(baseline.is_enabled for baseline in proposed.role_baselines):
        raise InvalidRequestError("Phải còn ít nhất một vai trò đang bật.")


class PolicyService:
    def __init__(
        self,
        versions: PolicyVersionRepository,
        directory: DirectoryReader,
        read_holdings: Callable[[str], Awaitable[frozenset[AccountPermissionSchema]]],
        on_activated: Callable[[], Awaitable[object]],
        event_publisher: AuditEventPublisher,
    ) -> None:
        self.event_publisher = event_publisher
        self._versions = versions
        self._directory = directory
        self._read_holdings = read_holdings
        self._on_activated = on_activated
        self._write_lock = asyncio.Lock()

    # ---- read ----------------------------------------------------------------
    async def get_overview(self, *, actor: Actor) -> PolicyOverviewSchema:
        open_version = await self._find_open()
        can_review = open_version is not None and actor.user_id not in open_version.editor_ids
        return PolicyOverviewSchema(active=await self._versions.get_active(), open=open_version, can_review=can_review)

    async def list_versions(self, query: PageQuery) -> Page[PolicyVersionSummarySchema]:
        """Newest first."""
        return paginate((_index_version(version) for version in await self._versions.list_newest_first()), query)

    async def get_version(self, number: int) -> PolicyVersionSchema:
        return await self._versions.get(number)

    async def preview_impact(self, number: int) -> PolicyImpactSchema:
        """Read-only: the version against the rules in force, on what everyone holds right now."""
        proposed, active = await self._versions.get(number), await self._versions.get_active()
        employees = await self._directory.list_employees()
        holdings = {employee.id: await self._read_holdings(employee.id) for employee in employees}
        return assess_policy_impact(active.policy, proposed.policy, employees, holdings, compared_with=active.number)

    # ---- IT_ADMIN: prepare a change ------------------------------------------
    @audited_admin_action(AuditAction.SAVE_POLICY_DRAFT, _describe_version)
    async def save_draft(
        self, *, policy: AccessPolicy, expected_revision: int | None, actor: Actor
    ) -> PolicyVersionSchema:
        """Creates the draft, or replaces its content. Nothing is in force yet."""
        async with self._write_lock:
            active = await self._versions.get_active()
            check_proposed_policy(active.policy, policy)
            draft = await self._find_open()
            if draft is None and expected_revision is None:
                return await self._create_draft(policy, active, actor)
            if draft is None or draft.revision != expected_revision:
                raise StaleRevisionError("Bản nháp vừa được người khác thay đổi. Tải lại trang rồi sửa tiếp.")
            return await self._store(
                draft,
                PolicyEvent.EDIT,
                policy=policy.model_copy(update={"version": draft.policy.version}),
                changes=compare_policies(active.policy, policy),
                editor_ids=tuple(dict.fromkeys((*draft.editor_ids, actor.user_id))),
            )

    @audited_admin_action(AuditAction.RESTORE_POLICY, _describe_version)
    async def restore_version(self, *, number: int, actor: Actor) -> PolicyVersionSchema:
        """Puts an old version into a new draft. It still needs approval, like any other change."""
        async with self._write_lock:
            if await self._find_open() is not None:
                raise InvalidRequestError("Đang có một bản nháp chưa xong. Hoàn tất hoặc hủy bản đó trước.")
            source, active = await self._versions.get(number), await self._versions.get_active()
            policy = merge_restored_policy(source.policy, active.policy)
            check_proposed_policy(active.policy, policy)
            if not compare_policies(active.policy, policy):
                raise InvalidRequestError(f"Phiên bản {number} không khác gì bộ luật đang hiệu lực.")
            return await self._create_draft(policy, active, actor, restored_from=number)

    @audited_admin_action(AuditAction.SUBMIT_POLICY, _describe_version)
    async def submit(self, *, number: int, expected_revision: int, note: str, actor: Actor) -> PolicyVersionSchema:
        async with self._write_lock:
            version = await self._get_checked(number, expected_revision)
            if version.status is PolicyVersionStatus.DRAFT and not version.changes:
                raise InvalidRequestError("Bản nháp chưa khác gì bộ luật đang hiệu lực.")
            return await self._store(
                version,
                PolicyEvent.SUBMIT,
                change_note=note,
                submitted_by=actor.name,
                submitted_at=datetime.now(UTC),
                editor_ids=tuple(dict.fromkeys((*version.editor_ids, actor.user_id))),
            )

    @audited_admin_action(AuditAction.WITHDRAW_POLICY, _describe_version)
    async def withdraw(self, *, number: int, expected_revision: int, actor: Actor) -> PolicyVersionSchema:
        async with self._write_lock:
            version = await self._get_checked(number, expected_revision)
            return await self._store(version, PolicyEvent.WITHDRAW, submitted_by=None, submitted_at=None)

    @audited_admin_action(AuditAction.DISCARD_POLICY_DRAFT, _describe_version)
    async def discard(self, *, number: int, expected_revision: int, actor: Actor) -> PolicyVersionSchema:
        async with self._write_lock:
            return await self._store(await self._get_checked(number, expected_revision), PolicyEvent.DISCARD)

    # ---- a second person (HITL): decide --------------------------------------
    @audited_admin_action(AuditAction.APPROVE_POLICY, _describe_version, allowed_roles=REVIEWER_ROLES)
    async def approve(
        self, *, number: int, expected_revision: int, note: str | None, actor: Actor
    ) -> PolicyVersionSchema:
        """In force from this moment for the Rule Engine, the agent and the drift alerts. No restart."""
        async with self._write_lock:
            version = await self._get_checked(number, expected_revision)
            self._require_second_person(version, actor)
            approved = self._move(version, PolicyEvent.APPROVE, **self._review(actor, note))
            previous = self._move(await self._versions.get_active(), PolicyEvent.SUPERSEDE)
            await self._versions.save(previous, approved)
        await self._on_activated()
        return approved

    @audited_admin_action(AuditAction.REJECT_POLICY, _describe_version, allowed_roles=REVIEWER_ROLES)
    async def reject(self, *, number: int, expected_revision: int, note: str, actor: Actor) -> PolicyVersionSchema:
        async with self._write_lock:
            version = await self._get_checked(number, expected_revision)
            self._require_second_person(version, actor)
            return await self._store(version, PolicyEvent.REJECT, **self._review(actor, note))

    # ---- helpers -------------------------------------------------------------
    async def _find_open(self) -> PolicyVersionSchema | None:
        return next((v for v in await self._versions.list_newest_first() if v.status in OPEN_STATUSES), None)

    async def _get_checked(self, number: int, expected_revision: int) -> PolicyVersionSchema:
        version = await self._versions.get(number)
        if version.revision != expected_revision:
            raise StaleRevisionError(f"Phiên bản {number} vừa thay đổi. Tải lại trang và xem lại trước khi tiếp tục.")
        return version

    @staticmethod
    def _require_second_person(version: PolicyVersionSchema, actor: Actor) -> None:
        if actor.user_id in version.editor_ids:
            raise PermissionDeniedError("Người soạn hoặc gửi thay đổi luật không được tự duyệt thay đổi đó.")

    @staticmethod
    def _review(actor: Actor, note: str | None) -> dict[str, object]:
        return {"reviewed_by": actor.name, "reviewed_at": datetime.now(UTC), "review_note": note}

    async def _create_draft(
        self, policy: AccessPolicy, active: PolicyVersionSchema, actor: Actor, *, restored_from: int | None = None
    ) -> PolicyVersionSchema:
        number = (await self._versions.list_newest_first())[0].number + 1
        now = datetime.now(UTC)
        draft = PolicyVersionSchema(
            number=number,
            revision=FIRST_REVISION,
            status=PolicyVersionStatus.DRAFT,
            restored_from=restored_from,
            editor_ids=(actor.user_id,),
            changes=compare_policies(active.policy, policy),
            created_by=actor.name,
            created_at=now,
            updated_at=now,
            policy=policy.model_copy(update={"version": str(number)}),
        )
        await self._versions.save(draft)
        return draft

    @staticmethod
    def _move(version: PolicyVersionSchema, event: PolicyEvent, **changes: object) -> PolicyVersionSchema:
        return version.model_copy(
            update={
                **changes,
                "status": next_policy_status(version.status, event),
                "revision": version.revision + 1,
                "updated_at": datetime.now(UTC),
            }
        )

    async def _store(self, version: PolicyVersionSchema, event: PolicyEvent, **changes: object) -> PolicyVersionSchema:
        moved = self._move(version, event, **changes)
        await self._versions.save(moved)
        return moved
