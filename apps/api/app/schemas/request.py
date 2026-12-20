"""API contract for access requests. Keep in step with apps/web/src/lib/types.ts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.core.enums import (
    ChangeAction,
    EmployeeStatus,
    ImpactKind,
    RequestStatus,
    RequestType,
    Role,
    Severity,
    SystemType,
)
from app.schemas.account import AccountPermissionSchema, PlannedChangeSchema
from app.schemas.explanation import AiExplanationSchema
from app.services.commands.report_builder import DryRunReport


class JobRoleSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    department: str
    title: str


class EmployeeSchema(BaseModel):
    id: str
    full_name: str
    email: str
    department: str
    title: str
    status: EmployeeStatus

    @property
    def job_role(self) -> JobRoleSchema:
        return JobRoleSchema(department=self.department, title=self.title)


class DiffItemSchema(BaseModel):
    system: SystemType
    resource: str
    permission: str
    action: ChangeAction
    note: str | None = None

    @classmethod
    def from_planned_change(cls, change: PlannedChangeSchema) -> "DiffItemSchema":
        return cls(**change.permission.model_dump(), action=change.action, note=change.note)


class ImpactedResourceSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    system: SystemType
    kind: ImpactKind
    name: str
    detail: str | None = None


class SodViolationSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rule_id: str
    severity: Severity
    title: str
    conflicting: tuple[AccountPermissionSchema, AccountPermissionSchema]


class DryRunResultSchema(BaseModel):
    generated_at: datetime
    diff: list[DiffItemSchema]
    blast_radius: list[ImpactedResourceSchema]
    sod_violations: list[SodViolationSchema]
    ai_explanation: AiExplanationSchema | None

    @classmethod
    def from_report(cls, report: DryRunReport, generated_at: datetime) -> "DryRunResultSchema":
        return cls(
            generated_at=generated_at,
            diff=[DiffItemSchema.from_planned_change(change) for change in report.changes],
            blast_radius=[ImpactedResourceSchema.model_validate(item) for item in report.blast_radius],
            sod_violations=[SodViolationSchema.model_validate(item) for item in report.sod_violations],
            ai_explanation=report.ai_explanation,
        )


class AccessRequestSchema(BaseModel):
    id: str
    type: RequestType
    status: RequestStatus
    employee: EmployeeSchema
    from_role: JobRoleSchema | None
    to_role: JobRoleSchema | None
    handover_keep_old_access: bool
    reason: str | None
    created_by: str
    created_at: datetime
    dry_run: DryRunResultSchema | None = None


class CreateRequestInput(BaseModel):
    type: RequestType
    employee_id: str
    to_role: JobRoleSchema | None = None
    handover_keep_old_access: bool = False
    reason: str | None = None


class LoginInput(BaseModel):
    role: Role


class SessionSchema(BaseModel):
    token: str
    role: Role
    name: str


class AuditLogSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    at: datetime
    actor: str
    actor_role: str
    action: str
    request_id: str | None
    detail: str
    prev_hash: str
    hash: str
