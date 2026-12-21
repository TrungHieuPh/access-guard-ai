"""Versions of the access rules: who changed what, who approved it, and what the change would do to people."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import DriftKind, PolicyChangeKind, PolicySection, PolicyVersionStatus, Severity, SystemType
from app.schemas.job_role import JobRoleSchema
from app.schemas.policy import AccessPolicy, NonEmptyText


class FieldChangeSchema(BaseModel):
    """One edited field, worded for the approver. Lists show only what was removed (before) and added (after)."""

    model_config = ConfigDict(frozen=True)

    field: str
    before: str | None = None
    after: str | None = None


class PolicyChangeSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    section: PolicySection
    kind: PolicyChangeKind
    key: str
    label: str
    fields: tuple[FieldChangeSchema, ...] = ()


class PolicyVersionSummarySchema(BaseModel):
    """`revision` grows with every save; writers send the one they saw, so nobody approves text they did not read."""

    number: int = Field(ge=1)
    revision: int = Field(ge=1)
    status: PolicyVersionStatus
    restored_from: int | None = None
    editor_ids: tuple[str, ...] = ()
    changes: tuple[PolicyChangeSchema, ...] = ()
    created_by: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    change_note: str | None = None
    submitted_by: str | None = None
    submitted_at: datetime | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    review_note: str | None = None


class PolicyVersionSchema(PolicyVersionSummarySchema):
    policy: AccessPolicy

    def to_summary(self) -> PolicyVersionSummarySchema:
        return PolicyVersionSummarySchema.model_validate(self.model_dump(exclude={"policy"}))


class PolicyOverviewSchema(BaseModel):
    active: PolicyVersionSchema
    open: PolicyVersionSchema | None
    """The one version being drafted or waiting for approval."""
    can_review: bool
    """False for anyone who edited the open version: rules need a second person."""


class PolicyViolationSchema(BaseModel):
    employee_id: str
    employee_name: str
    rule_id: str
    severity: Severity
    title: str


class PolicyFindingSchema(BaseModel):
    employee_id: str
    employee_name: str
    system: SystemType
    kind: DriftKind
    severity: Severity
    detail: str


class BaselineConflictSchema(BaseModel):
    """A role whose own package breaks a SoD rule: every request for it would be flagged or blocked."""

    job_role: JobRoleSchema
    rule_id: str
    severity: Severity


class PolicyImpactSchema(BaseModel):
    compared_with: int
    new_violations: list[PolicyViolationSchema]
    resolved_violations: list[PolicyViolationSchema]
    new_findings: list[PolicyFindingSchema]
    changed_findings: list[PolicyFindingSchema]
    resolved_findings: list[PolicyFindingSchema]
    baseline_conflicts: list[BaselineConflictSchema]


# ---- input -------------------------------------------------------------------------------
class SavePolicyDraftInput(BaseModel):
    """The whole rule set. `expected_revision` is None only when starting a new draft."""

    policy: AccessPolicy
    expected_revision: int | None = None


class PolicyRevisionInput(BaseModel):
    expected_revision: int


class PolicyNoteInput(PolicyRevisionInput):
    note: NonEmptyText


class ApprovePolicyInput(PolicyRevisionInput):
    note: NonEmptyText | None = None
