"""The agent's read-only tools. Every call is validated, timed and recorded as a step of the run.

Read-only by construction: DirectoryReader, ActivePolicySource and AccessInspector have no write method.
"""

from collections.abc import Awaitable, Callable, Collection, Mapping
from dataclasses import dataclass
from time import perf_counter
from typing import Any, Protocol

from pydantic import BaseModel, Field, JsonValue, ValidationError
from pydantic_core import to_jsonable_python

from app.core.enums import AgentToolName, PolicyDocument
from app.core.exceptions import DomainError, NotFoundError, PermissionDeniedError
from app.core.text import normalise_text
from app.schemas.account import AccountPermissionSchema
from app.schemas.agent import (
    AgentStepSchema,
    EmployeeAccessSchema,
    EmployeeSummarySchema,
    JobRoleOptionSchema,
)
from app.schemas.job_role import JobRoleSchema
from app.schemas.policy_passage import PolicyPassageSchema
from app.schemas.request import CreateRequestInput, DryRunResultSchema, EmployeeSchema
from app.services.agent.mentions import clean_message, find_mentions, find_tags
from app.services.agent.person_tasks import PersonTask, split_by_person
from app.services.agent.text_matching import match_employees, split_words
from app.services.policy.documents import read_policy_document
from app.services.policy.search import DEFAULT_PASSAGE_LIMIT, MAX_QUERY_LENGTH, PolicySearch
from app.services.repositories import ActivePolicySource, DirectoryReader

MAX_EMPLOYEE_MATCHES = 20

# Without these the agent could neither identify anyone nor prove that a proposal is safe.
REQUIRED_TOOLS = frozenset({AgentToolName.FIND_EMPLOYEE, AgentToolName.LIST_JOB_ROLES, AgentToolName.SIMULATE_CHANGE})


class AccessInspector(Protocol):
    async def list_current_permissions(self, employee_id: str) -> frozenset[AccountPermissionSchema]: ...

    async def simulate_change(self, request_input: CreateRequestInput) -> DryRunResultSchema: ...


class FindEmployeeArgs(BaseModel):
    query: str


class EmployeeIdArgs(BaseModel):
    employee_id: str


class ReadPolicyArgs(BaseModel):
    document: PolicyDocument


class SearchPolicyArgs(BaseModel):
    query: str = Field(min_length=1, max_length=MAX_QUERY_LENGTH)


class NoArgs(BaseModel):
    pass


@dataclass(frozen=True)
class AgentTool:
    description: str
    """Written for the LLM; the UI has its own translated text."""
    arguments: type[BaseModel]
    handler: Callable[[Any], Awaitable[object]]


class AgentToolbox:
    """One per run."""

    def __init__(
        self,
        directory: DirectoryReader,
        policy_source: ActivePolicySource,
        access: AccessInspector,
        enabled_tools: Collection[AgentToolName],
        policy_search: PolicySearch | None = None,
    ) -> None:
        """Without a policy search, `search_policy` is not offered even when enabled."""
        self._directory = directory
        self._policy_source = policy_source
        self._access = access
        self._policy_search = policy_search
        available = self._build_tools()
        self.tools = {name: tool for name, tool in available.items() if name in REQUIRED_TOOLS | set(enabled_tools)}
        self.steps: list[AgentStepSchema] = []

    def _build_tools(self) -> dict[AgentToolName, AgentTool]:
        tools = {
            AgentToolName.FIND_EMPLOYEE: AgentTool(
                "Tìm nhân viên theo mã, email, họ tên hoặc tên gọi. "
                f"Trả về tối đa {MAX_EMPLOYEE_MATCHES} ứng viên; nếu có nhiều người trùng, hãy hỏi mã hoặc email.",
                FindEmployeeArgs,
                self._find_employee,
            ),
            AgentToolName.LIST_JOB_ROLES: AgentTool(
                "Liệt kê các vai trò có gói quyền chuẩn, kèm tên gọi khác.", NoArgs, self._list_job_roles
            ),
            AgentToolName.SIMULATE_CHANGE: AgentTool(
                "Chạy thử (dry-run) một thay đổi: quyền thêm/giữ/thu hồi, xung đột SoD, tài nguyên bị ảnh hưởng. "
                "Không thay đổi hệ thống nào.",
                CreateRequestInput,
                self._simulate_change,
            ),
            AgentToolName.GET_EMPLOYEE_ACCESS: AgentTool(
                "Xem quyền hiện có trên các hệ thống và tài nguyên một nhân viên đang sở hữu.",
                EmployeeIdArgs,
                self._get_employee_access,
            ),
            AgentToolName.GET_ROLE_BASELINE: AgentTool(
                "Xem gói quyền chuẩn của một vai trò.", JobRoleSchema, self._get_role_baseline
            ),
            AgentToolName.READ_POLICY: AgentTool(
                "Đọc toàn văn một chính sách cấp quyền.", ReadPolicyArgs, self._read_policy
            ),
        }
        if self._policy_search is not None:
            tools[AgentToolName.SEARCH_POLICY] = AgentTool(
                "Tìm các đoạn chính sách liên quan tới một câu hỏi (luật SoD, quyền theo vai trò, checklist).",
                SearchPolicyArgs,
                self._search_policy,
            )
        return tools

    # ---- calling -------------------------------------------------------------
    async def call(self, name: AgentToolName, arguments: Mapping[str, object]) -> Any:
        """Runs a tool and records the step, failed calls included. Raises DomainError or ValidationError."""
        started_at = perf_counter()
        try:
            result = await self._run(name, arguments)
        except (DomainError, ValidationError) as error:
            self._record(name, arguments, str(error), started_at, is_successful=False)
            raise
        self._record(name, arguments, to_jsonable_python(result), started_at, is_successful=True)
        return result

    async def _run(self, name: AgentToolName, arguments: Mapping[str, object]) -> object:
        tool = self.tools.get(name)
        if tool is None:
            raise PermissionDeniedError(f"Công cụ {name} đang bị tắt.")
        return await tool.handler(tool.arguments.model_validate(arguments))

    def _record(
        self,
        name: AgentToolName,
        arguments: Mapping[str, object],
        output: JsonValue,
        started_at: float,
        *,
        is_successful: bool,
    ) -> None:
        self.steps.append(
            AgentStepSchema(
                tool=name,
                arguments=dict(arguments),
                output=output,
                is_successful=is_successful,
                elapsed_ms=round((perf_counter() - started_at) * 1000),
            )
        )

    # ---- typed shortcuts for the deterministic code ----------------------------
    async def split_by_person(self, message: str) -> list[PersonTask]:
        """Everyone the message names, looked up in one pass. Recorded as one find_employee step."""
        started_at = perf_counter()
        text = clean_message(message)
        employees = await self._directory.list_employees()
        mentions = find_mentions(text, employees, self.get_job_roles(), find_tags(message))
        tasks = split_by_person(text, mentions)
        found = {item.id: item for task in tasks for item in task.candidates[:MAX_EMPLOYEE_MATCHES]}
        output = to_jsonable_python([EmployeeSummarySchema.from_employee(employee) for employee in found.values()])
        self._record(AgentToolName.FIND_EMPLOYEE, {"query": message}, output, started_at, is_successful=True)
        return tasks

    async def find_named_employee(self, employee_id: str, message: str) -> EmployeeSchema | None:
        """The employee, if the message contains the given name."""
        try:
            employee = await self._directory.get_employee(employee_id.strip().upper())
        except NotFoundError:
            return None
        given_name = normalise_text(employee.full_name).split()[-1]
        return employee if given_name in split_words(normalise_text(message)) else None

    def get_job_roles(self) -> list[JobRoleOptionSchema]:
        return [
            JobRoleOptionSchema(department=role.department, title=role.title, aliases=role.aliases)
            for role in self._policy_source.get_active_policy().role_baselines
            if role.is_enabled
        ]

    async def list_job_roles(self) -> list[JobRoleOptionSchema]:
        return await self.call(AgentToolName.LIST_JOB_ROLES, {})

    async def simulate(self, proposal: CreateRequestInput) -> DryRunResultSchema:
        return await self.call(AgentToolName.SIMULATE_CHANGE, proposal.model_dump(mode="json"))

    # ---- handlers --------------------------------------------------------------
    async def _find_employee(self, arguments: FindEmployeeArgs) -> list[EmployeeSummarySchema]:
        matches = match_employees(arguments.query, await self._directory.list_employees())
        return [EmployeeSummarySchema.from_employee(employee) for employee in matches[:MAX_EMPLOYEE_MATCHES]]

    async def _list_job_roles(self, _: NoArgs) -> list[JobRoleOptionSchema]:
        return self.get_job_roles()

    async def _simulate_change(self, proposal: CreateRequestInput) -> DryRunResultSchema:
        return await self._access.simulate_change(proposal)

    async def _get_employee_access(self, arguments: EmployeeIdArgs) -> EmployeeAccessSchema:
        employee = await self._directory.get_employee(arguments.employee_id)
        permissions = await self._access.list_current_permissions(employee.id)
        assets = await self._directory.list_owned_assets(employee.id)
        return EmployeeAccessSchema(
            employee_id=employee.id,
            permissions=sorted(permissions, key=lambda item: (item.system, item.resource, item.permission)),
            owned_assets=[asset.name for asset in assets],
        )

    async def _get_role_baseline(self, job_role: JobRoleSchema) -> list[AccountPermissionSchema]:
        baseline = await self._directory.get_role_baseline(job_role)
        return sorted(baseline, key=lambda item: (item.system, item.resource, item.permission))

    async def _read_policy(self, arguments: ReadPolicyArgs) -> str:
        return read_policy_document(arguments.document, self._policy_source.get_active_policy())

    async def _search_policy(self, arguments: SearchPolicyArgs) -> list[PolicyPassageSchema]:
        if self._policy_search is None:
            return []
        return await self._policy_search.search(arguments.query, DEFAULT_PASSAGE_LIMIT)
