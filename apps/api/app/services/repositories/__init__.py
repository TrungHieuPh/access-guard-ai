"""Storage contracts (DIP). Services depend on these Protocols, never on a concrete store.

Two implementations, picked by STORAGE_BACKEND in app/services/storage.py:
- memory: in_memory.py, with the policy versions in a file (file_policy.py);
- postgres: the sql package.
"""

from collections.abc import Callable, Sequence
from typing import Protocol

from app.schemas.account import AccountPermissionSchema
from app.schemas.agent import AgentConfigurationSchema, AgentRunSchema
from app.schemas.alert import DriftAlertSchema, DriftAlertSummarySchema
from app.schemas.page import Page, PageQuery
from app.schemas.policy import AccessPolicy
from app.schemas.policy_passage import PolicyPassageSchema
from app.schemas.policy_version import PolicyVersionSchema
from app.schemas.request import AccessRequestSchema, AuditLogSchema, EmployeeSchema, JobRoleSchema
from app.services.commands.base import ExecutionSnapshot
from app.services.policy.passages import PolicyPassage
from app.services.rule_engine.blast_radius import ImpactedResource


class ActivePolicySource(Protocol):
    """The rules in force right now. All that the Rule Engine callers and the agent get: it has no write method."""

    def get_active_policy(self) -> AccessPolicy: ...


class PolicyVersionRepository(ActivePolicySource, Protocol):
    """Every version of the access rules. There is always exactly one active version, and no delete."""

    async def get_active(self) -> PolicyVersionSchema: ...

    async def get(self, number: int) -> PolicyVersionSchema:
        """Raises NotFoundError when the version does not exist."""
        ...

    async def list_newest_first(self) -> list[PolicyVersionSchema]: ...

    async def save(self, *changed_versions: PolicyVersionSchema) -> None:
        """All or nothing: activating a version and closing the previous one must land together."""
        ...


class DirectoryReader(Protocol):
    """HR directory, role baselines (from the rules in force) and the assets each employee owns."""

    async def list_employees(self) -> list[EmployeeSchema]:
        """The whole company: only for full scans and impact previews, never for a request that shows a list."""
        ...

    async def list_employee_page(self, query: PageQuery) -> Page[EmployeeSchema]: ...

    async def get_employee(self, employee_id: str) -> EmployeeSchema:
        """Raises NotFoundError when the employee does not exist."""
        ...

    async def list_job_roles(self) -> list[JobRoleSchema]:
        """Only the roles that can be requested (enabled)."""
        ...

    async def get_role_baseline(self, job_role: JobRoleSchema) -> frozenset[AccountPermissionSchema]:
        """Disabled roles included: people may still be in one. Raises NotFoundError for unknown roles."""
        ...

    async def list_owned_assets(self, employee_id: str) -> list[ImpactedResource]: ...


class DirectoryRepository(DirectoryReader, Protocol):
    """Kept apart from DirectoryReader so that read-only callers (the agent) never see the write."""

    async def save_employee(self, employee: EmployeeSchema) -> None: ...


class AccessRequestRepository(Protocol):
    async def next_request_id(self) -> str: ...

    async def save(self, access_request: AccessRequestSchema) -> None: ...

    async def get(self, request_id: str) -> AccessRequestSchema:
        """Raises NotFoundError when the request does not exist."""
        ...

    async def list_page(self, query: PageQuery) -> Page[AccessRequestSchema]:
        """Newest first."""
        ...


class SnapshotRepository(Protocol):
    """Pre-execution snapshots (permissions and HR record), the only source of truth for rollback."""

    async def save(self, request_id: str, snapshot: ExecutionSnapshot) -> None: ...

    async def get(self, request_id: str) -> ExecutionSnapshot:
        """Raises NotFoundError when the request was never executed."""
        ...


class DriftAlertRepository(Protocol):
    async def next_alert_id(self) -> str: ...

    async def save(self, alert: DriftAlertSchema) -> None: ...

    async def get(self, alert_id: str) -> DriftAlertSchema:
        """Raises NotFoundError when the alert does not exist."""
        ...

    async def list_open(self) -> list[DriftAlertSchema]:
        """Every unresolved alert of the company, oldest first."""
        ...

    async def list_by_employee(self, employee_id: str) -> list[DriftAlertSchema]:
        """Oldest first, resolved ones included."""
        ...

    async def list_page(self, query: PageQuery) -> Page[DriftAlertSchema]:
        """Unresolved alerts before resolved ones, each oldest first."""
        ...

    async def summarise_open(self) -> DriftAlertSummarySchema: ...


AuditEntryBuilder = Callable[[AuditLogSchema | None, int], AuditLogSchema]
"""Builds the next entry from the current last one (None when the log is empty) and the next sequence number."""


class AuditLogRepository(Protocol):
    """Append-only: there is deliberately no update or delete."""

    async def append_next(self, build_entry: AuditEntryBuilder) -> AuditLogSchema:
        """Reads the tail and appends in one atomic step, so concurrent writers never chain onto the same entry."""
        ...

    async def list_page(self, query: PageQuery) -> Page[AuditLogSchema]:
        """Newest first."""
        ...


class AgentConfigurationRepository(Protocol):
    async def get(self) -> AgentConfigurationSchema: ...

    async def save(self, configuration: AgentConfigurationSchema) -> None: ...


class AgentRunRepository(Protocol):
    async def next_run_id(self) -> str: ...

    async def save(self, run: AgentRunSchema) -> None:
        """Adds the run, or replaces the stored one with the same id."""
        ...

    async def get(self, run_id: str) -> AgentRunSchema:
        """Raises NotFoundError when the run does not exist."""
        ...

    async def list_page(self, query: PageQuery, *, actor_id: str | None = None) -> Page[AgentRunSchema]:
        """Newest first. `actor_id` keeps only the runs that person started."""
        ...


class PolicyPassageIndex(Protocol):
    """The policy documents cut into passages, with one vector each when embeddings are available."""

    async def get_fingerprint(self) -> str | None:
        """What the stored passages were built from; None while the index is empty."""
        ...

    async def replace(
        self, fingerprint: str, passages: Sequence[PolicyPassage], embeddings: Sequence[Sequence[float]] | None
    ) -> None:
        """All or nothing. `embeddings`, when given, holds one vector per passage, in the same order."""
        ...

    async def search_by_embedding(self, embedding: Sequence[float], limit: int) -> list[PolicyPassageSchema]:
        """Closest first, by cosine similarity. Empty when the passages were stored without vectors."""
        ...

    async def search_by_keyword(self, query: str, limit: int) -> list[PolicyPassageSchema]:
        """Most query words first; accents and case ignored. Passages sharing no word are left out."""
        ...
