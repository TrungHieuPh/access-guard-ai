"""In-memory repositories for the demo. State resets when the API process restarts."""

from collections.abc import Mapping

from app.core.exceptions import NotFoundError
from app.schemas.account import AccountPermissionSchema
from app.schemas.agent import AgentConfigurationSchema, AgentRunSchema
from app.schemas.alert import DriftAlertSchema
from app.schemas.request import AccessRequestSchema, AuditLogSchema, EmployeeSchema, JobRoleSchema
from app.services.commands.base import ExecutionSnapshot
from app.services.repositories import ActivePolicySource
from app.services.rule_engine.blast_radius import ImpactedResource

FIRST_REQUEST_NUMBER = 1001
FIRST_ALERT_NUMBER = 1


class InMemoryDirectoryRepository:
    def __init__(
        self,
        employees: list[EmployeeSchema],
        policy_source: ActivePolicySource,
        owned_assets: Mapping[str, list[ImpactedResource]],
    ) -> None:
        self._employees = {employee.id: employee for employee in employees}
        self._policy_source = policy_source
        self._owned_assets = dict(owned_assets)

    async def list_employees(self) -> list[EmployeeSchema]:
        return [employee.model_copy() for employee in self._employees.values()]

    async def get_employee(self, employee_id: str) -> EmployeeSchema:
        employee = self._employees.get(employee_id)
        if employee is None:
            raise NotFoundError(f"Không tìm thấy nhân sự {employee_id}")
        return employee.model_copy()

    async def save_employee(self, employee: EmployeeSchema) -> None:
        self._employees[employee.id] = employee.model_copy()

    async def list_job_roles(self) -> list[JobRoleSchema]:
        baselines = self._policy_source.get_active_policy().role_baselines
        return [baseline.job_role for baseline in baselines if baseline.is_enabled]

    async def get_role_baseline(self, job_role: JobRoleSchema) -> frozenset[AccountPermissionSchema]:
        baseline = self._policy_source.get_active_policy().permissions_by_role().get(job_role)
        if baseline is None:
            message = f"Không có baseline quyền cho vai trò {job_role.department}/{job_role.title}."
            same_title = [role for role in await self.list_job_roles() if role.title == job_role.title]
            if same_title:
                message += f" Chức danh này thuộc phòng ban: {', '.join(role.department for role in same_title)}."
            raise NotFoundError(message)
        return baseline

    async def list_owned_assets(self, employee_id: str) -> list[ImpactedResource]:
        return list(self._owned_assets.get(employee_id, []))


class InMemoryAccessRequestRepository:
    def __init__(self) -> None:
        self._requests: dict[str, AccessRequestSchema] = {}
        self._next_number = FIRST_REQUEST_NUMBER

    async def next_request_id(self) -> str:
        request_id = f"REQ-{self._next_number}"
        self._next_number += 1
        return request_id

    async def save(self, access_request: AccessRequestSchema) -> None:
        self._requests[access_request.id] = access_request.model_copy(deep=True)

    async def get(self, request_id: str) -> AccessRequestSchema:
        access_request = self._requests.get(request_id)
        if access_request is None:
            raise NotFoundError(f"Không tìm thấy yêu cầu {request_id}")
        return access_request.model_copy(deep=True)

    async def list_newest_first(self) -> list[AccessRequestSchema]:
        return [access_request.model_copy(deep=True) for access_request in reversed(self._requests.values())]


class InMemorySnapshotRepository:
    def __init__(self) -> None:
        self._snapshots: dict[str, ExecutionSnapshot] = {}

    async def save(self, request_id: str, snapshot: ExecutionSnapshot) -> None:
        self._snapshots[request_id] = snapshot

    async def get(self, request_id: str) -> ExecutionSnapshot:
        snapshot = self._snapshots.get(request_id)
        if snapshot is None:
            raise NotFoundError(f"Không có snapshot để rollback yêu cầu {request_id}")
        return snapshot


class InMemoryDriftAlertRepository:
    def __init__(self) -> None:
        self._alerts: dict[str, DriftAlertSchema] = {}
        self._next_number = FIRST_ALERT_NUMBER

    async def next_alert_id(self) -> str:
        alert_id = f"ALT-{self._next_number:02d}"
        self._next_number += 1
        return alert_id

    async def save(self, alert: DriftAlertSchema) -> None:
        self._alerts[alert.id] = alert.model_copy(deep=True)

    async def get(self, alert_id: str) -> DriftAlertSchema:
        alert = self._alerts.get(alert_id)
        if alert is None:
            raise NotFoundError(f"Không tìm thấy cảnh báo {alert_id}")
        return alert.model_copy(deep=True)

    async def list_all(self) -> list[DriftAlertSchema]:
        return [alert.model_copy(deep=True) for alert in self._alerts.values()]


class InMemoryAuditLogRepository:
    def __init__(self) -> None:
        self._entries: list[AuditLogSchema] = []

    async def append(self, entry: AuditLogSchema) -> None:
        self._entries.append(entry)

    async def get_last(self) -> AuditLogSchema | None:
        return self._entries[-1] if self._entries else None

    async def count(self) -> int:
        return len(self._entries)

    async def list_newest_first(self) -> list[AuditLogSchema]:
        return list(reversed(self._entries))


class InMemoryAgentConfigurationRepository:
    def __init__(self, configuration: AgentConfigurationSchema) -> None:
        self._configuration = configuration

    async def get(self) -> AgentConfigurationSchema:
        return self._configuration

    async def save(self, configuration: AgentConfigurationSchema) -> None:
        self._configuration = configuration


class InMemoryAgentRunRepository:
    def __init__(self) -> None:
        self._runs: list[AgentRunSchema] = []

    async def next_run_id(self) -> str:
        return f"RUN-{len(self._runs) + 1:04d}"

    async def save(self, run: AgentRunSchema) -> None:
        self._runs.append(run)

    async def list_newest_first(self, *, limit: int, actor_id: str | None = None) -> list[AgentRunSchema]:
        visible = [run for run in reversed(self._runs) if actor_id is None or run.created_by_id == actor_id]
        return visible[:limit]
