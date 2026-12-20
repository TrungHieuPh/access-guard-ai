"""FastAPI dependencies: current actor from the JWT, and the wired services (DIP via Depends)."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.enums import Role
from app.core.security import Actor, decode_access_token
from app.services.ai.llm_risk_explainer import build_risk_explainer
from app.services.ai.risk_explainer import RiskExplainer
from app.services.commands.state_machine import AccessRequestStateMachine
from app.services.events.listeners import AuditLogListener
from app.services.events.publisher import AuditEventPublisher
from app.services.provisioners.factory import ProvisionerFactory
from app.services.provisioning_facade import ProvisioningFacade
from app.services.repositories import AuditLogRepository, DirectoryRepository
from app.services.repositories.in_memory import (
    InMemoryAccessRequestRepository,
    InMemoryAuditLogRepository,
    InMemorySnapshotRepository,
)
from app.services.seed import build_seeded_directory, build_seeded_system_store

_bearer = HTTPBearer(auto_error=True)


@dataclass(frozen=True)
class ServiceContainer:
    facade: ProvisioningFacade
    directory: DirectoryRepository
    audit_logs: AuditLogRepository


def build_service_container(risk_explainer: RiskExplainer) -> ServiceContainer:
    """Composition root: the only place that picks concrete stores and provisioners."""
    directory = build_seeded_directory()
    audit_logs = InMemoryAuditLogRepository()
    publisher = AuditEventPublisher()
    publisher.subscribe(AuditLogListener(audit_logs))
    facade = ProvisioningFacade(
        provisioner_factory=ProvisionerFactory(build_seeded_system_store()),
        state_machine=AccessRequestStateMachine(),
        risk_explainer=risk_explainer,
        event_publisher=publisher,
        access_requests=InMemoryAccessRequestRepository(),
        directory=directory,
        snapshots=InMemorySnapshotRepository(),
    )
    return ServiceContainer(facade, directory, audit_logs)


@lru_cache
def get_service_container() -> ServiceContainer:
    return build_service_container(build_risk_explainer(get_settings()))


def get_current_actor(credentials: Annotated[HTTPAuthorizationCredentials, Depends(_bearer)]) -> Actor:
    try:
        claims = decode_access_token(credentials.credentials)
        return Actor(user_id=str(claims["sub"]), name=str(claims.get("name", claims["sub"])), role=Role(claims["role"]))
    except (jwt.PyJWTError, KeyError, ValueError) as error:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from error


Container = Annotated[ServiceContainer, Depends(get_service_container)]


def get_provisioning_facade(container: Container) -> ProvisioningFacade:
    return container.facade


def get_directory(container: Container) -> DirectoryRepository:
    return container.directory


def get_audit_logs(container: Container) -> AuditLogRepository:
    return container.audit_logs


CurrentActor = Annotated[Actor, Depends(get_current_actor)]
Facade = Annotated[ProvisioningFacade, Depends(get_provisioning_facade)]
Directory = Annotated[DirectoryRepository, Depends(get_directory)]
AuditLogs = Annotated[AuditLogRepository, Depends(get_audit_logs)]
