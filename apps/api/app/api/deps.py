"""FastAPI dependencies: current actor from the JWT, and the wired services (DIP via Depends)."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.enums import Role
from app.core.security import Actor, decode_access_token
from app.services.agent.llm_planner import build_llm_planner_factory
from app.services.agent.service import AgentService, build_default_configuration
from app.services.ai.embeddings import Embedder, build_embedder
from app.services.ai.llm_risk_explainer import build_risk_explainer
from app.services.ai.risk_explainer import RiskExplainer
from app.services.ai.workflow import RiskExplanationWorkflow
from app.services.commands.state_machine import AccessRequestStateMachine
from app.services.drift_monitor import DriftMonitor
from app.services.events.listeners import AuditLogListener
from app.services.events.publisher import AuditEventPublisher
from app.services.policy.search import PolicySearchService
from app.services.policy.service import PolicyService
from app.services.provisioners.factory import ProvisionerFactory
from app.services.provisioning_facade import ProvisioningFacade
from app.services.repositories import AuditLogRepository, DirectoryRepository
from app.services.request_batches import RequestBatchService
from app.services.seed import DEMO_COMPANY, CompanyData, build_seeded_system_store
from app.services.storage import LifecycleHook, build_stores

_bearer = HTTPBearer(auto_error=True)


@dataclass(frozen=True)
class ServiceContainer:
    facade: ProvisioningFacade
    directory: DirectoryRepository
    audit_logs: AuditLogRepository
    agent: AgentService
    policy: PolicyService
    request_batches: RequestBatchService
    start: LifecycleHook
    """Await before serving: the PostgreSQL stores load the rules in force and seed an empty database here."""
    stop: LifecycleHook


def build_service_container(
    risk_explainer: RiskExplainer,
    settings: Settings,
    company: CompanyData = DEMO_COMPANY,
    embedder: Embedder | None = None,
) -> ServiceContainer:
    """Composition root: the only place that picks concrete stores (via build_stores) and provisioners.

    Without an embedder the policy search matches words only.
    """
    stores = build_stores(settings, company, build_default_configuration(settings.llm_model))
    policy_versions, directory = stores.policy_versions, stores.directory
    policy_search = PolicySearchService(policy_versions, stores.policy_passages, embedder)
    publisher = AuditEventPublisher()
    publisher.subscribe(AuditLogListener(stores.audit_logs))
    # The four systems stay mocked in memory whatever the backend: they stand in for GitHub, Jira... not our data.
    provisioner_factory = ProvisionerFactory(build_seeded_system_store(company))
    drift_monitor = DriftMonitor(provisioner_factory, directory, policy_versions, stores.drift_alerts, publisher)
    facade = ProvisioningFacade(
        provisioner_factory=provisioner_factory,
        state_machine=AccessRequestStateMachine(),
        risk_explainer=RiskExplanationWorkflow(risk_explainer, policy_search),
        event_publisher=publisher,
        access_requests=stores.access_requests,
        directory=directory,
        policy_source=policy_versions,
        snapshots=stores.snapshots,
        drift_monitor=drift_monitor,
    )
    agent = AgentService(
        directory=directory,
        policy_source=policy_versions,
        access=facade,
        configurations=stores.agent_configurations,
        runs=stores.agent_runs,
        event_publisher=publisher,
        llm_planner_factory=build_llm_planner_factory(settings),
        allowed_models=(settings.llm_model, *settings.agent_allowed_models),
        policy_search=policy_search,
    )
    policy = PolicyService(
        versions=policy_versions,
        directory=directory,
        read_holdings=facade.list_current_permissions,
        on_activated=drift_monitor.scan,
        event_publisher=publisher,
    )
    return ServiceContainer(
        facade=facade,
        directory=directory,
        audit_logs=stores.audit_logs,
        agent=agent,
        policy=policy,
        request_batches=RequestBatchService(facade),
        start=stores.start,
        stop=stores.stop,
    )


@lru_cache
def get_service_container() -> ServiceContainer:
    settings = get_settings()
    return build_service_container(build_risk_explainer(settings), settings, embedder=build_embedder(settings))


def get_current_actor(credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)]) -> Actor:
    try:
        claims = decode_access_token(credentials.credentials)
        return Actor(
            user_id=str(claims["sub"]), name=str(claims.get("name", claims["sub"])), role=Role(str(claims["role"]))
        )
    except (jwt.PyJWTError, KeyError, ValueError) as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from error


Container = Annotated[ServiceContainer, Depends(get_service_container)]


def get_provisioning_facade(container: Container) -> ProvisioningFacade:
    return container.facade


def get_directory(container: Container) -> DirectoryRepository:
    return container.directory


def get_audit_logs(container: Container) -> AuditLogRepository:
    return container.audit_logs


def get_agent_service(container: Container) -> AgentService:
    return container.agent


def get_policy_service(container: Container) -> PolicyService:
    return container.policy


def get_request_batches(container: Container) -> RequestBatchService:
    return container.request_batches


CurrentActor = Annotated[Actor, Depends(get_current_actor)]
Facade = Annotated[ProvisioningFacade, Depends(get_provisioning_facade)]
RequestBatches = Annotated[RequestBatchService, Depends(get_request_batches)]
Directory = Annotated[DirectoryRepository, Depends(get_directory)]
AuditLogs = Annotated[AuditLogRepository, Depends(get_audit_logs)]
Agent = Annotated[AgentService, Depends(get_agent_service)]
Policy = Annotated[PolicyService, Depends(get_policy_service)]
