"""Access requests, rollback snapshots, drift alerts and the audit log in PostgreSQL."""

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import SessionFactory
from app.core.enums import DriftKind, Severity, SystemType
from app.core.identifiers import format_alert_id, format_request_id
from app.models.tables import (
    ACCESS_REQUEST_NUMBERS,
    DRIFT_ALERT_NUMBERS,
    AccessRequestRow,
    AuditLogRow,
    DriftAlertRow,
    ExecutionSnapshotRow,
)
from app.schemas.account import AccountPermissionSchema
from app.schemas.alert import DriftAlertSchema, DriftAlertSummarySchema
from app.schemas.page import Page, PageQuery
from app.schemas.request import AccessRequestSchema, AuditLogSchema, EmployeeSchema
from app.services.commands.base import ExecutionSnapshot
from app.services.repositories import AuditEntryBuilder
from app.services.repositories.not_found import alert_not_found, request_not_found, snapshot_not_found
from app.services.repositories.paging import build_search_key
from app.services.repositories.sql.querying import fetch_page, next_number, upsert


# ---- access requests -------------------------------------------------------------------------------------
def _to_access_request(row: AccessRequestRow) -> AccessRequestSchema:
    return AccessRequestSchema.model_validate(row.document)


class SqlAccessRequestRepository:
    def __init__(self, sessions: SessionFactory) -> None:
        self._sessions = sessions

    async def next_request_id(self) -> str:
        async with self._sessions.begin() as session:
            return format_request_id(await next_number(session, ACCESS_REQUEST_NUMBERS))

    async def save(self, access_request: AccessRequestSchema) -> None:
        employee = access_request.employee
        values = {
            "id": access_request.id,
            "employee_id": employee.id,
            "status": access_request.status,
            "created_at": access_request.created_at,
            "document": access_request.model_dump(mode="json"),
            "search_key": build_search_key(access_request.id, employee.id, employee.full_name, employee.email),
        }
        async with self._sessions.begin() as session:
            await upsert(session, AccessRequestRow, "id", values)

    async def get(self, request_id: str) -> AccessRequestSchema:
        async with self._sessions() as session:
            row = await session.get(AccessRequestRow, request_id)
            if row is None:
                raise request_not_found(request_id)
            return _to_access_request(row)

    async def list_page(self, query: PageQuery) -> Page[AccessRequestSchema]:
        async with self._sessions() as session:
            return await fetch_page(
                session,
                select(AccessRequestRow),
                query,
                AccessRequestRow.search_key,
                (AccessRequestRow.position.desc(),),
                _to_access_request,
            )


# ---- rollback snapshots ----------------------------------------------------------------------------------
class _SnapshotDocument(BaseModel):
    permissions: dict[SystemType, list[AccountPermissionSchema]]
    employee: EmployeeSchema

    @classmethod
    def from_snapshot(cls, snapshot: ExecutionSnapshot) -> "_SnapshotDocument":
        permissions = {system: sorted(held, key=_permission_order) for system, held in snapshot.permissions.items()}
        return cls(permissions=permissions, employee=snapshot.employee)

    def to_snapshot(self) -> ExecutionSnapshot:
        permissions = {system: frozenset(held) for system, held in self.permissions.items()}
        return ExecutionSnapshot(permissions=permissions, employee=self.employee)


def _permission_order(permission: AccountPermissionSchema) -> tuple[str, str]:
    return (permission.resource, permission.permission)


class SqlSnapshotRepository:
    def __init__(self, sessions: SessionFactory) -> None:
        self._sessions = sessions

    async def save(self, request_id: str, snapshot: ExecutionSnapshot) -> None:
        document = _SnapshotDocument.from_snapshot(snapshot).model_dump(mode="json")
        async with self._sessions.begin() as session:
            await upsert(session, ExecutionSnapshotRow, "request_id", {"request_id": request_id, "document": document})

    async def get(self, request_id: str) -> ExecutionSnapshot:
        async with self._sessions() as session:
            row = await session.get(ExecutionSnapshotRow, request_id)
            if row is None:
                raise snapshot_not_found(request_id)
            return _SnapshotDocument.model_validate(row.document).to_snapshot()


# ---- drift alerts ----------------------------------------------------------------------------------------
def _to_alert(row: DriftAlertRow) -> DriftAlertSchema:
    return DriftAlertSchema.model_validate(row.document)


class SqlDriftAlertRepository:
    def __init__(self, sessions: SessionFactory) -> None:
        self._sessions = sessions

    async def next_alert_id(self) -> str:
        async with self._sessions.begin() as session:
            return format_alert_id(await next_number(session, DRIFT_ALERT_NUMBERS))

    async def save(self, alert: DriftAlertSchema) -> None:
        employee = alert.employee
        values = {
            "id": alert.id,
            "employee_id": employee.id,
            "kind": alert.kind,
            "severity": alert.severity,
            "is_open": alert.is_open,
            "detected_at": alert.detected_at,
            "document": alert.model_dump(mode="json"),
            "search_key": build_search_key(
                alert.id, employee.id, employee.full_name, employee.email, alert.system, alert.detail
            ),
        }
        async with self._sessions.begin() as session:
            await upsert(session, DriftAlertRow, "id", values)

    async def get(self, alert_id: str) -> DriftAlertSchema:
        async with self._sessions() as session:
            row = await session.get(DriftAlertRow, alert_id)
            if row is None:
                raise alert_not_found(alert_id)
            return _to_alert(row)

    async def list_open(self) -> list[DriftAlertSchema]:
        async with self._sessions() as session:
            statement = select(DriftAlertRow).where(DriftAlertRow.is_open).order_by(DriftAlertRow.position)
            return [_to_alert(row) for row in await session.scalars(statement)]

    async def list_by_employee(self, employee_id: str) -> list[DriftAlertSchema]:
        async with self._sessions() as session:
            statement = select(DriftAlertRow).where(DriftAlertRow.employee_id == employee_id)
            return [_to_alert(row) for row in await session.scalars(statement.order_by(DriftAlertRow.position))]

    async def list_page(self, query: PageQuery) -> Page[DriftAlertSchema]:
        async with self._sessions() as session:
            return await fetch_page(
                session,
                select(DriftAlertRow),
                query,
                DriftAlertRow.search_key,
                (DriftAlertRow.is_open.desc(), DriftAlertRow.position),
                _to_alert,
            )

    async def summarise_open(self) -> DriftAlertSummarySchema:
        statement = select(
            func.count().filter(DriftAlertRow.kind == DriftKind.GHOST_ACCOUNT),
            func.count().filter(DriftAlertRow.kind == DriftKind.EXCESS_ACCESS),
            func.count().filter(DriftAlertRow.severity == Severity.CRITICAL),
        ).where(DriftAlertRow.is_open)
        async with self._sessions() as session:
            ghost_accounts, excess_access, critical = (await session.execute(statement)).one()
        return DriftAlertSummarySchema(
            open_ghost_accounts=ghost_accounts, open_excess_access=excess_access, open_critical=critical
        )


# ---- audit log -------------------------------------------------------------------------------------------
def _to_audit_log(row: AuditLogRow) -> AuditLogSchema:
    return AuditLogSchema.model_validate(row, from_attributes=True)


# Any fixed number, the same in every API process: the lock that makes "read the tail, append" one step.
AUDIT_LOG_LOCK_KEY = 190_001


class SqlAuditLogRepository:
    """Append-only: no update or delete, in the code or in the table's use."""

    def __init__(self, sessions: SessionFactory) -> None:
        self._sessions = sessions

    async def append_next(self, build_entry: AuditEntryBuilder) -> AuditLogSchema:
        """The transaction-scoped advisory lock serialises writers across processes; it is released on commit."""
        async with self._sessions.begin() as session:
            await session.execute(select(func.pg_advisory_xact_lock(AUDIT_LOG_LOCK_KEY)))
            entry = build_entry(await _get_last(session), await _count(session) + 1)
            search_key = build_search_key(
                entry.id, entry.actor, entry.actor_role, entry.action, entry.request_id, entry.detail
            )
            session.add(AuditLogRow(**entry.model_dump(), search_key=search_key))
        return entry

    async def list_page(self, query: PageQuery) -> Page[AuditLogSchema]:
        async with self._sessions() as session:
            return await fetch_page(
                session,
                select(AuditLogRow),
                query,
                AuditLogRow.search_key,
                (AuditLogRow.position.desc(),),
                _to_audit_log,
            )


async def _get_last(session: AsyncSession) -> AuditLogSchema | None:
    row = await session.scalar(select(AuditLogRow).order_by(AuditLogRow.position.desc()).limit(1))
    return _to_audit_log(row) if row else None


async def _count(session: AsyncSession) -> int:
    return await session.scalar(select(func.count()).select_from(AuditLogRow)) or 0
