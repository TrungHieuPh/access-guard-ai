"""The access agent's configuration and run history in PostgreSQL."""

from sqlalchemy import select

from app.core.database import SessionFactory
from app.core.identifiers import format_run_id
from app.models.tables import AGENT_RUN_NUMBERS, AgentConfigurationRow, AgentRunRow
from app.schemas.agent import AgentConfigurationSchema, AgentRunSchema
from app.schemas.page import Page, PageQuery
from app.services.repositories.not_found import run_not_found
from app.services.repositories.paging import build_search_key
from app.services.repositories.sql.querying import fetch_page, next_number, upsert

AGENT_CONFIGURATION_ID = 1


class SqlAgentConfigurationRepository:
    def __init__(self, sessions: SessionFactory, default_configuration: AgentConfigurationSchema) -> None:
        """`default_configuration` applies until an IT admin saves one."""
        self._sessions = sessions
        self._default_configuration = default_configuration

    async def get(self) -> AgentConfigurationSchema:
        async with self._sessions() as session:
            row = await session.get(AgentConfigurationRow, AGENT_CONFIGURATION_ID)
            if row is None:
                return self._default_configuration
            return AgentConfigurationSchema.model_validate(row.document)

    async def save(self, configuration: AgentConfigurationSchema) -> None:
        values = {"id": AGENT_CONFIGURATION_ID, "document": configuration.model_dump(mode="json")}
        async with self._sessions.begin() as session:
            await upsert(session, AgentConfigurationRow, "id", values)


def _to_run(row: AgentRunRow) -> AgentRunSchema:
    return AgentRunSchema.model_validate(row.document)


class SqlAgentRunRepository:
    def __init__(self, sessions: SessionFactory) -> None:
        self._sessions = sessions

    async def next_run_id(self) -> str:
        async with self._sessions.begin() as session:
            return format_run_id(await next_number(session, AGENT_RUN_NUMBERS))

    async def save(self, run: AgentRunSchema) -> None:
        request_ids = [item.request_id for item in run.items]
        values = {
            "id": run.id,
            "created_by_id": run.created_by_id,
            "created_at": run.created_at,
            "document": run.model_dump(mode="json"),
            "search_key": build_search_key(run.id, run.message, run.created_by, *request_ids),
        }
        async with self._sessions.begin() as session:
            await upsert(session, AgentRunRow, "id", values)

    async def get(self, run_id: str) -> AgentRunSchema:
        async with self._sessions() as session:
            row = await session.get(AgentRunRow, run_id)
            if row is None:
                raise run_not_found(run_id)
            return _to_run(row)

    async def list_page(self, query: PageQuery, *, actor_id: str | None = None) -> Page[AgentRunSchema]:
        statement = select(AgentRunRow)
        if actor_id is not None:
            statement = statement.where(AgentRunRow.created_by_id == actor_id)
        async with self._sessions() as session:
            return await fetch_page(
                session, statement, query, AgentRunRow.search_key, (AgentRunRow.position.desc(),), _to_run
            )
