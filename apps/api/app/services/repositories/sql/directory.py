"""HR directory and owned assets in PostgreSQL. Role baselines still come from the rules in force."""

from collections.abc import Mapping

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import SessionFactory
from app.core.enums import ImpactKind, SystemType
from app.models.tables import EmployeeRow, OwnedAssetRow
from app.schemas.account import AccountPermissionSchema
from app.schemas.page import Page, PageQuery
from app.schemas.request import EmployeeSchema, JobRoleSchema
from app.services.repositories import ActivePolicySource
from app.services.repositories.not_found import employee_not_found
from app.services.repositories.paging import build_search_key
from app.services.repositories.role_baselines import RoleBaselineLookup
from app.services.repositories.sql.querying import fetch_page, upsert
from app.services.rule_engine.blast_radius import ImpactedResource


def _employee_values(employee: EmployeeSchema) -> dict[str, object]:
    return {
        **employee.model_dump(mode="json"),
        "search_key": build_search_key(
            employee.id, employee.full_name, employee.email, employee.department, employee.title
        ),
    }


def _to_employee(row: EmployeeRow) -> EmployeeSchema:
    return EmployeeSchema.model_validate(row, from_attributes=True)


def _to_owned_asset(row: OwnedAssetRow) -> ImpactedResource:
    return ImpactedResource(SystemType(row.system), ImpactKind(row.kind), row.name, row.detail)


class SqlDirectoryRepository:
    def __init__(self, sessions: SessionFactory, policy_source: ActivePolicySource) -> None:
        self._sessions = sessions
        self._role_baselines = RoleBaselineLookup(policy_source)

    async def seed_if_empty(
        self, employees: list[EmployeeSchema], owned_assets: Mapping[str, list[ImpactedResource]]
    ) -> bool:
        """Loads the demo company into an empty database. Returns False, changing nothing, once anyone is stored."""
        async with self._sessions.begin() as session:
            if await session.scalar(select(exists().select_from(EmployeeRow))):
                return False
            for employee in employees:
                await upsert(session, EmployeeRow, "id", _employee_values(employee))
            await _insert_owned_assets(session, owned_assets)
            return True

    async def list_employees(self) -> list[EmployeeSchema]:
        async with self._sessions() as session:
            rows = await session.scalars(select(EmployeeRow).order_by(EmployeeRow.position))
            return [_to_employee(row) for row in rows]

    async def list_employee_page(self, query: PageQuery) -> Page[EmployeeSchema]:
        async with self._sessions() as session:
            return await fetch_page(
                session, select(EmployeeRow), query, EmployeeRow.search_key, (EmployeeRow.position,), _to_employee
            )

    async def get_employee(self, employee_id: str) -> EmployeeSchema:
        async with self._sessions() as session:
            row = await session.get(EmployeeRow, employee_id)
            if row is None:
                raise employee_not_found(employee_id)
            return _to_employee(row)

    async def save_employee(self, employee: EmployeeSchema) -> None:
        async with self._sessions.begin() as session:
            await upsert(session, EmployeeRow, "id", _employee_values(employee))

    async def list_job_roles(self) -> list[JobRoleSchema]:
        return self._role_baselines.list_job_roles()

    async def get_role_baseline(self, job_role: JobRoleSchema) -> frozenset[AccountPermissionSchema]:
        return self._role_baselines.get_role_baseline(job_role)

    async def list_owned_assets(self, employee_id: str) -> list[ImpactedResource]:
        async with self._sessions() as session:
            statement = select(OwnedAssetRow).where(OwnedAssetRow.employee_id == employee_id)
            return [_to_owned_asset(row) for row in await session.scalars(statement.order_by(OwnedAssetRow.id))]


async def _insert_owned_assets(session: AsyncSession, owned_assets: Mapping[str, list[ImpactedResource]]) -> None:
    session.add_all(
        OwnedAssetRow(
            employee_id=employee_id, system=asset.system, kind=asset.kind, name=asset.name, detail=asset.detail
        )
        for employee_id, assets in owned_assets.items()
        for asset in assets
    )
