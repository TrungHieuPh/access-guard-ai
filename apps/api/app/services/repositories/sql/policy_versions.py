"""Policy versions in PostgreSQL.

The Rule Engine reads the rules in force synchronously (ActivePolicySource), so the active version is also kept in
memory: loaded by `load()` at startup and refreshed after every save and every `get_active()`. With several API
processes, one that did not make the change sees it at its next `get_active()` call.
"""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import SessionFactory
from app.core.enums import PolicyVersionStatus
from app.core.exceptions import PolicyStoreError
from app.models.tables import PolicyVersionRow
from app.schemas.policy import AccessPolicy
from app.schemas.policy_version import PolicyVersionSchema
from app.services.repositories.not_found import policy_version_not_found
from app.services.repositories.sql.querying import upsert

SEED_VERSION_NUMBER = 1


def _to_version(row: PolicyVersionRow) -> PolicyVersionSchema:
    return PolicyVersionSchema.model_validate(row.document)


def _values(version: PolicyVersionSchema) -> dict[str, object]:
    return {"number": version.number, "status": version.status, "document": version.model_dump(mode="json")}


def _is_active(version: PolicyVersionSchema) -> bool:
    return version.status is PolicyVersionStatus.ACTIVE


class SqlPolicyVersionRepository:
    def __init__(self, sessions: SessionFactory, seed_policy: AccessPolicy) -> None:
        self._sessions = sessions
        self._seed = PolicyVersionSchema(
            number=SEED_VERSION_NUMBER, revision=1, status=PolicyVersionStatus.ACTIVE, policy=seed_policy
        )
        self._active: PolicyVersionSchema | None = None

    async def load(self) -> None:
        """Stores the seed rules as version 1, then caches the active version.

        Does nothing to a database that already has version 1 or another active version: approved rules win.
        """
        async with self._sessions.begin() as session:
            await session.execute(insert(PolicyVersionRow).values(**_values(self._seed)).on_conflict_do_nothing())
        await self.get_active()

    def get_active_policy(self) -> AccessPolicy:
        if self._active is None:
            raise PolicyStoreError("Kho phiên bản luật chưa được nạp: gọi load() khi khởi động.")
        return self._active.policy

    async def get_active(self) -> PolicyVersionSchema:
        async with self._sessions() as session:
            self._active = await _find_active(session)
        return self._active

    async def get(self, number: int) -> PolicyVersionSchema:
        async with self._sessions() as session:
            row = await session.get(PolicyVersionRow, number)
            if row is None:
                raise policy_version_not_found(number)
            return _to_version(row)

    async def list_newest_first(self) -> list[PolicyVersionSchema]:
        async with self._sessions() as session:
            rows = await session.scalars(select(PolicyVersionRow).order_by(PolicyVersionRow.number.desc()))
            return [_to_version(row) for row in rows]

    async def save(self, *changed_versions: PolicyVersionSchema) -> None:
        """One transaction. The version that stops being active is written first, so the one-active index holds."""
        async with self._sessions.begin() as session:
            for version in sorted(changed_versions, key=_is_active):
                await upsert(session, PolicyVersionRow, "number", _values(version))
            active = await _find_active(session)
        # Only after the commit: the cache must never be ahead of the database.
        self._active = active


async def _find_active(session: AsyncSession) -> PolicyVersionSchema:
    statement = select(PolicyVersionRow).where(PolicyVersionRow.status == PolicyVersionStatus.ACTIVE)
    row = await session.scalar(statement)
    if row is None:
        raise PolicyStoreError("Kho phiên bản luật không có phiên bản nào đang hiệu lực.")
    return _to_version(row)
