"""Storage contracts (DIP). Services depend on these Protocols, never on a concrete store.

Today the only implementation is in-memory (in_memory.py); a SQLAlchemy/PostgreSQL one replaces it later
without touching the facade.
"""

from typing import Protocol

from app.schemas.account import AccountPermissionSchema
from app.schemas.request import AccessRequestSchema, AuditLogSchema, EmployeeSchema, JobRoleSchema
from app.services.commands.base import PermissionSnapshot
from app.services.rule_engine.blast_radius import ImpactedResource


class DirectoryRepository(Protocol):
    """HR directory, role baselines (policies/role-access.md) and the assets each employee owns."""

    async def list_employees(self) -> list[EmployeeSchema]: ...

    async def get_employee(self, employee_id: str) -> EmployeeSchema:
        """Raises NotFoundError when the employee does not exist."""
        ...

    async def list_job_roles(self) -> list[JobRoleSchema]: ...

    async def get_role_baseline(self, job_role: JobRoleSchema) -> frozenset[AccountPermissionSchema]:
        """Raises NotFoundError when the role has no baseline."""
        ...

    async def list_owned_assets(self, employee_id: str) -> list[ImpactedResource]: ...


class AccessRequestRepository(Protocol):
    async def next_request_id(self) -> str: ...

    async def save(self, access_request: AccessRequestSchema) -> None: ...

    async def get(self, request_id: str) -> AccessRequestSchema:
        """Raises NotFoundError when the request does not exist."""
        ...

    async def list_newest_first(self) -> list[AccessRequestSchema]: ...


class SnapshotRepository(Protocol):
    """Pre-execution permission snapshots, the only source of truth for rollback."""

    async def save(self, request_id: str, snapshot: PermissionSnapshot) -> None: ...

    async def get(self, request_id: str) -> PermissionSnapshot:
        """Raises NotFoundError when the request was never executed."""
        ...


class AuditLogRepository(Protocol):
    """Append-only: there is deliberately no update or delete."""

    async def append(self, entry: AuditLogSchema) -> None: ...

    async def get_last(self) -> AuditLogSchema | None: ...

    async def count(self) -> int: ...

    async def list_newest_first(self) -> list[AuditLogSchema]: ...
