"""In-memory repositories for the demo. State resets when the API process restarts."""

from collections.abc import Mapping

from app.core.exceptions import NotFoundError
from app.schemas.account import AccountPermissionSchema
from app.schemas.request import AccessRequestSchema, AuditLogSchema, EmployeeSchema, JobRoleSchema
from app.services.commands.base import PermissionSnapshot
from app.services.rule_engine.blast_radius import ImpactedResource

FIRST_REQUEST_NUMBER = 1001


class InMemoryDirectoryRepository:
    def __init__(
        self,
        employees: list[EmployeeSchema],
        role_baselines: Mapping[JobRoleSchema, frozenset[AccountPermissionSchema]],
        owned_assets: Mapping[str, list[ImpactedResource]],
    ) -> None:
        self._employees = {employee.id: employee for employee in employees}
        self._role_baselines = dict(role_baselines)
        self._owned_assets = dict(owned_assets)

    async def list_employees(self) -> list[EmployeeSchema]:
        return list(self._employees.values())

    async def get_employee(self, employee_id: str) -> EmployeeSchema:
        employee = self._employees.get(employee_id)
        if employee is None:
            raise NotFoundError(f"Không tìm thấy nhân sự {employee_id}")
        return employee

    async def list_job_roles(self) -> list[JobRoleSchema]:
        return list(self._role_baselines)

    async def get_role_baseline(self, job_role: JobRoleSchema) -> frozenset[AccountPermissionSchema]:
        baseline = self._role_baselines.get(job_role)
        if baseline is None:
            raise NotFoundError(f"Không có baseline quyền cho vai trò {job_role.department}/{job_role.title}")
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
        self._snapshots: dict[str, PermissionSnapshot] = {}

    async def save(self, request_id: str, snapshot: PermissionSnapshot) -> None:
        self._snapshots[request_id] = dict(snapshot)

    async def get(self, request_id: str) -> PermissionSnapshot:
        snapshot = self._snapshots.get(request_id)
        if snapshot is None:
            raise NotFoundError(f"Không có snapshot để rollback yêu cầu {request_id}")
        return dict(snapshot)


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
