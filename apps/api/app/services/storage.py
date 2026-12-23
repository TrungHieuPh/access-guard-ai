"""Factory of the repositories: the one place that knows which storage backend STORAGE_BACKEND picks."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.core.config import Settings
from app.core.database import build_engine, build_session_factory
from app.core.enums import StorageBackend
from app.schemas.agent import AgentConfigurationSchema
from app.services.policy_catalog import get_seed_policy
from app.services.repositories import (
    AccessRequestRepository,
    AgentConfigurationRepository,
    AgentRunRepository,
    AuditLogRepository,
    DirectoryRepository,
    DriftAlertRepository,
    PolicyPassageIndex,
    PolicyVersionRepository,
    SnapshotRepository,
)
from app.services.repositories.file_policy import FilePolicyVersionRepository
from app.services.repositories.in_memory import (
    InMemoryAccessRequestRepository,
    InMemoryAgentConfigurationRepository,
    InMemoryAgentRunRepository,
    InMemoryAuditLogRepository,
    InMemoryDriftAlertRepository,
    InMemoryPolicyPassageIndex,
    InMemorySnapshotRepository,
)
from app.services.repositories.sql.agent import SqlAgentConfigurationRepository, SqlAgentRunRepository
from app.services.repositories.sql.directory import SqlDirectoryRepository
from app.services.repositories.sql.policy_passages import SqlPolicyPassageIndex
from app.services.repositories.sql.policy_versions import SqlPolicyVersionRepository
from app.services.repositories.sql.records import (
    SqlAccessRequestRepository,
    SqlAuditLogRepository,
    SqlDriftAlertRepository,
    SqlSnapshotRepository,
)
from app.services.seed import CompanyData, build_seeded_directory

LifecycleHook = Callable[[], Awaitable[None]]


async def _do_nothing() -> None:
    return None


@dataclass(frozen=True)
class Stores:
    policy_versions: PolicyVersionRepository
    directory: DirectoryRepository
    access_requests: AccessRequestRepository
    snapshots: SnapshotRepository
    drift_alerts: DriftAlertRepository
    audit_logs: AuditLogRepository
    agent_configurations: AgentConfigurationRepository
    agent_runs: AgentRunRepository
    policy_passages: PolicyPassageIndex
    start: LifecycleHook = _do_nothing
    """Must finish before the first request: loads the rules in force and seeds an empty database."""
    stop: LifecycleHook = _do_nothing
    """Releases the database connections."""


def build_stores(settings: Settings, company: CompanyData, agent_configuration: AgentConfigurationSchema) -> Stores:
    if settings.storage_backend is StorageBackend.POSTGRES:
        return _build_postgres_stores(settings, company, agent_configuration)
    return _build_memory_stores(settings, company, agent_configuration)


def _build_memory_stores(
    settings: Settings, company: CompanyData, agent_configuration: AgentConfigurationSchema
) -> Stores:
    """State resets on restart, except the approved rules, kept in a file under POLICY_STORE_DIR."""
    policy_versions = FilePolicyVersionRepository(settings.policy_store_dir, get_seed_policy())
    return Stores(
        policy_versions=policy_versions,
        directory=build_seeded_directory(policy_versions, company),
        access_requests=InMemoryAccessRequestRepository(),
        snapshots=InMemorySnapshotRepository(),
        drift_alerts=InMemoryDriftAlertRepository(),
        audit_logs=InMemoryAuditLogRepository(),
        agent_configurations=InMemoryAgentConfigurationRepository(agent_configuration),
        agent_runs=InMemoryAgentRunRepository(),
        policy_passages=InMemoryPolicyPassageIndex(),
    )


def _build_postgres_stores(
    settings: Settings, company: CompanyData, agent_configuration: AgentConfigurationSchema
) -> Stores:
    """The schema must already be migrated (`alembic upgrade head`): the API never creates or alters tables."""
    engine = build_engine(settings)
    sessions = build_session_factory(engine)
    policy_versions = SqlPolicyVersionRepository(sessions, get_seed_policy())
    directory = SqlDirectoryRepository(sessions, policy_versions)

    async def start() -> None:
        await policy_versions.load()
        await directory.seed_if_empty(company.employees, company.owned_assets)

    return Stores(
        policy_versions=policy_versions,
        directory=directory,
        access_requests=SqlAccessRequestRepository(sessions),
        snapshots=SqlSnapshotRepository(sessions),
        drift_alerts=SqlDriftAlertRepository(sessions),
        audit_logs=SqlAuditLogRepository(sessions),
        agent_configurations=SqlAgentConfigurationRepository(sessions, agent_configuration),
        agent_runs=SqlAgentRunRepository(sessions),
        policy_passages=SqlPolicyPassageIndex(sessions),
        start=start,
        stop=engine.dispose,
    )
