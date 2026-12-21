"""API contract for the access agent: its configuration, tools and run history. Keep in step with types.ts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from app.core.enums import (
    AgentEngine,
    AgentOutcome,
    AgentToolName,
    AuditAction,
    ClarificationCode,
    EmployeeStatus,
    RequestType,
)
from app.schemas.account import AccountPermissionSchema
from app.schemas.job_role import JobRoleSchema
from app.schemas.request import DryRunResultSchema, EmployeeSchema

MIN_TOOL_CALLS = 4
MAX_TOOL_CALLS = 20
DEFAULT_TOOL_CALLS = 10
MIN_PEOPLE_PER_RUN = 1
MAX_PEOPLE_PER_RUN = 50
DEFAULT_PEOPLE_PER_RUN = 10
MIN_MESSAGE_LENGTH = 5
MAX_MESSAGE_LENGTH = 4000


# ---- what the tools return -------------------------------------------------
class EmployeeSummarySchema(BaseModel):
    """An employee as the agent sees one. No email: the LLM does not need it."""

    id: str
    full_name: str
    department: str
    title: str
    status: EmployeeStatus

    @classmethod
    def from_employee(cls, employee: EmployeeSchema) -> "EmployeeSummarySchema":
        return cls(**employee.model_dump(exclude={"email"}))


class JobRoleOptionSchema(BaseModel):
    department: str
    title: str
    aliases: tuple[str, ...]

    @property
    def job_role(self) -> JobRoleSchema:
        return JobRoleSchema(department=self.department, title=self.title)


class EmployeeAccessSchema(BaseModel):
    employee_id: str
    permissions: list[AccountPermissionSchema]
    owned_assets: list[str]


# ---- runs ------------------------------------------------------------------
class ClarificationSchema(BaseModel):
    """What the user must add. The options are what they can click on; the agent never picks one itself."""

    code: ClarificationCode
    question: str | None = None
    """Free text: the LLM's question (QUESTION) or the reason of a failed check (CHECK_FAILED)."""
    employee_options: list[EmployeeSchema] = []
    role_options: list[JobRoleSchema] = []
    limit: int | None = None
    """Only for TOO_MANY_PEOPLE."""


class AgentStepSchema(BaseModel):
    tool: AgentToolName
    arguments: dict[str, object]
    output: JsonValue
    """What the tool returned, or the error message when `is_successful` is false."""
    is_successful: bool
    elapsed_ms: int


class AgentRunInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(min_length=MIN_MESSAGE_LENGTH, max_length=MAX_MESSAGE_LENGTH)


class AgentRunItemSchema(BaseModel):
    """One person of the message. Every person the user wrote has an item, whatever became of it."""

    position: int
    mention: str
    """The person as the user wrote them."""
    text: str
    """The part of the message about this person; becomes the reason of the request."""
    outcome: AgentOutcome
    employee: EmployeeSchema | None = None
    request_type: RequestType | None = None
    to_role: JobRoleSchema | None = None
    handover_keep_old_access: bool = False
    reason: str | None = None
    """The reason of the proposed request: `text`, plus a note when the old access was dropped."""
    avoided_rule_ids: list[str] = []
    """CRITICAL SoD rules the original request broke; the proposal drops the old access to avoid them."""
    simulation: DryRunResultSchema | None = None
    clarification: ClarificationSchema | None = None
    rationale: str | None = None
    request_id: str | None = None


class ResolveRunItemInput(BaseModel):
    """The user's answer for one item. What is left out keeps the value the agent already understood."""

    employee_id: str | None = None
    request_type: RequestType | None = None
    to_role: JobRoleSchema | None = None


class AgentRunSchema(BaseModel):
    id: str
    message: str
    engine: AgentEngine
    is_fallback: bool
    """True when the LLM failed and the rule-based planner answered instead."""
    steps: list[AgentStepSchema]
    items: list[AgentRunItemSchema]
    clarification: ClarificationSchema | None = None
    """Only when the message as a whole could not be used; there are no items then."""
    created_by: str
    created_by_id: str
    created_at: datetime
    elapsed_ms: int


# ---- management ------------------------------------------------------------
class UpdateAgentConfigurationInput(BaseModel):
    is_enabled: bool
    can_create_drafts: bool
    model: str
    max_tool_calls: int = Field(ge=MIN_TOOL_CALLS, le=MAX_TOOL_CALLS)
    max_people_per_run: int = Field(ge=MIN_PEOPLE_PER_RUN, le=MAX_PEOPLE_PER_RUN)
    enabled_tools: list[AgentToolName]


class AgentConfigurationSchema(UpdateAgentConfigurationInput):
    model_config = ConfigDict(frozen=True)

    updated_by: str | None = None
    updated_at: datetime | None = None


class AgentToolSchema(BaseModel):
    name: AgentToolName
    is_required: bool


class AgentOverviewSchema(BaseModel):
    configuration: AgentConfigurationSchema
    engine: AgentEngine
    available_models: list[str]
    tools: list[AgentToolSchema]
    forbidden_actions: list[AuditAction]
    """Actions that only a person can take. No tool exists for them and no setting can add one."""
    min_tool_calls: int = MIN_TOOL_CALLS
    max_tool_calls: int = MAX_TOOL_CALLS
    min_people_per_run: int = MIN_PEOPLE_PER_RUN
    max_people_per_run: int = MAX_PEOPLE_PER_RUN
