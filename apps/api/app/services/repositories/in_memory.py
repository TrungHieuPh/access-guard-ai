"""In-memory repositories for the demo. State resets when the API process restarts."""

from collections.abc import Mapping

from app.core.enums import DriftKind, Severity
from app.core.exceptions import NotFoundError
from app.schemas.account import AccountPermissionSchema
from app.schemas.agent import AgentConfigurationSchema, AgentRunSchema
from app.schemas.alert import DriftAlertSchema, DriftAlertSummarySchema
from app.schemas.page import Page, PageQuery
from app.schemas.request import AccessRequestSchema, AuditLogSchema, EmployeeSchema, JobRoleSchema
from app.services.commands.base import ExecutionSnapshot
from app.services.repositories import ActivePolicySource
from app.services.repositories.paging import IndexedRow, index_row, paginate
from app.services.rule_engine.blast_radius import ImpactedResource

FIRST_REQUEST_NUMBER = 1001
FIRST_ALERT_NUMBER = 1


def _index_employee(employee: EmployeeSchema) -> IndexedRow[EmployeeSchema]:
    return index_row(
        employee.model_copy(), employee.id, employee.full_name, employee.email, employee.department, employee.title
    )


class InMemoryDirectoryRepository:
    def __init__(
        self,
        employees: list[EmployeeSchema],
        policy_source: ActivePolicySource,
        owned_assets: Mapping[str, list[ImpactedResource]],
    ) -> None:
        self._employees = {employee.id: _index_employee(employee) for employee in employees}
        self._policy_source = policy_source
        self._owned_assets = dict(owned_assets)

    async def list_employees(self) -> list[EmployeeSchema]:
        return [indexed.row.model_copy() for indexed in self._employees.values()]

    async def list_employee_page(self, query: PageQuery) -> Page[EmployeeSchema]:
        return paginate(self._employees.values(), query)

    async def get_employee(self, employee_id: str) -> EmployeeSchema:
        indexed = self._employees.get(employee_id)
        if indexed is None:
            raise NotFoundError(f"Không tìm thấy nhân sự {employee_id}")
        return indexed.row.model_copy()

    async def save_employee(self, employee: EmployeeSchema) -> None:
        self._employees[employee.id] = _index_employee(employee)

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
        self._requests: dict[str, IndexedRow[AccessRequestSchema]] = {}
        self._next_number = FIRST_REQUEST_NUMBER

    async def next_request_id(self) -> str:
        request_id = f"REQ-{self._next_number}"
        self._next_number += 1
        return request_id

    async def save(self, access_request: AccessRequestSchema) -> None:
        employee = access_request.employee
        self._requests[access_request.id] = index_row(
            access_request.model_copy(deep=True), access_request.id, employee.id, employee.full_name, employee.email
        )

    async def get(self, request_id: str) -> AccessRequestSchema:
        indexed = self._requests.get(request_id)
        if indexed is None:
            raise NotFoundError(f"Không tìm thấy yêu cầu {request_id}")
        return indexed.row.model_copy(deep=True)

    async def list_page(self, query: PageQuery) -> Page[AccessRequestSchema]:
        return paginate(reversed(self._requests.values()), query)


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
        self._alerts: dict[str, IndexedRow[DriftAlertSchema]] = {}
        self._alert_ids_by_employee: dict[str, list[str]] = {}
        self._next_number = FIRST_ALERT_NUMBER

    async def next_alert_id(self) -> str:
        alert_id = f"ALT-{self._next_number:02d}"
        self._next_number += 1
        return alert_id

    async def save(self, alert: DriftAlertSchema) -> None:
        employee = alert.employee
        if alert.id not in self._alerts:
            self._alert_ids_by_employee.setdefault(employee.id, []).append(alert.id)
        self._alerts[alert.id] = index_row(
            alert.model_copy(deep=True),
            alert.id,
            employee.id,
            employee.full_name,
            employee.email,
            alert.system,
            alert.detail,
        )

    async def get(self, alert_id: str) -> DriftAlertSchema:
        indexed = self._alerts.get(alert_id)
        if indexed is None:
            raise NotFoundError(f"Không tìm thấy cảnh báo {alert_id}")
        return indexed.row.model_copy(deep=True)

    async def list_open(self) -> list[DriftAlertSchema]:
        return [indexed.row.model_copy(deep=True) for indexed in self._alerts.values() if indexed.row.is_open]

    async def list_by_employee(self, employee_id: str) -> list[DriftAlertSchema]:
        return [await self.get(alert_id) for alert_id in self._alert_ids_by_employee.get(employee_id, [])]

    async def list_page(self, query: PageQuery) -> Page[DriftAlertSchema]:
        return paginate(sorted(self._alerts.values(), key=lambda indexed: not indexed.row.is_open), query)

    async def summarise_open(self) -> DriftAlertSummarySchema:
        open_alerts = [indexed.row for indexed in self._alerts.values() if indexed.row.is_open]
        return DriftAlertSummarySchema(
            open_ghost_accounts=sum(alert.kind is DriftKind.GHOST_ACCOUNT for alert in open_alerts),
            open_excess_access=sum(alert.kind is DriftKind.EXCESS_ACCESS for alert in open_alerts),
            open_critical=sum(alert.severity is Severity.CRITICAL for alert in open_alerts),
        )


class InMemoryAuditLogRepository:
    def __init__(self) -> None:
        self._entries: list[IndexedRow[AuditLogSchema]] = []

    async def append(self, entry: AuditLogSchema) -> None:
        self._entries.append(
            index_row(entry, entry.id, entry.actor, entry.actor_role, entry.action, entry.request_id, entry.detail)
        )

    async def get_last(self) -> AuditLogSchema | None:
        return self._entries[-1].row if self._entries else None

    async def count(self) -> int:
        return len(self._entries)

    async def list_page(self, query: PageQuery) -> Page[AuditLogSchema]:
        return paginate(reversed(self._entries), query)


class InMemoryAgentConfigurationRepository:
    def __init__(self, configuration: AgentConfigurationSchema) -> None:
        self._configuration = configuration

    async def get(self) -> AgentConfigurationSchema:
        return self._configuration

    async def save(self, configuration: AgentConfigurationSchema) -> None:
        self._configuration = configuration


class InMemoryAgentRunRepository:
    def __init__(self) -> None:
        self._runs: dict[str, IndexedRow[AgentRunSchema]] = {}

    async def next_run_id(self) -> str:
        return f"RUN-{len(self._runs) + 1:04d}"

    async def save(self, run: AgentRunSchema) -> None:
        request_ids = [item.request_id for item in run.items]
        self._runs[run.id] = index_row(run, run.id, run.message, run.created_by, *request_ids)

    async def get(self, run_id: str) -> AgentRunSchema:
        indexed = self._runs.get(run_id)
        if indexed is None:
            raise NotFoundError(f"Không tìm thấy lượt chạy {run_id}")
        return indexed.row

    async def list_page(self, query: PageQuery, *, actor_id: str | None = None) -> Page[AgentRunSchema]:
        visible = (
            run for run in reversed(self._runs.values()) if actor_id is None or run.row.created_by_id == actor_id
        )
        return paginate(visible, query)
