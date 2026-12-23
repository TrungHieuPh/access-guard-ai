"""In-memory repositories for the demo. State resets when the API process restarts."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.core.enums import DriftKind, PolicySearchMethod, Severity
from app.core.identifiers import (
    FIRST_ALERT_NUMBER,
    FIRST_REQUEST_NUMBER,
    FIRST_RUN_NUMBER,
    format_alert_id,
    format_request_id,
    format_run_id,
)
from app.schemas.account import AccountPermissionSchema
from app.schemas.agent import AgentConfigurationSchema, AgentRunSchema
from app.schemas.alert import DriftAlertSchema, DriftAlertSummarySchema
from app.schemas.page import Page, PageQuery
from app.schemas.policy_passage import PolicyPassageSchema
from app.schemas.request import AccessRequestSchema, AuditLogSchema, EmployeeSchema, JobRoleSchema
from app.services.commands.base import ExecutionSnapshot
from app.services.policy.keyword_match import build_passage_search_key, score_keyword_match, to_query_words
from app.services.policy.passages import PolicyPassage
from app.services.repositories import ActivePolicySource, AuditEntryBuilder
from app.services.repositories.not_found import (
    alert_not_found,
    employee_not_found,
    request_not_found,
    run_not_found,
    snapshot_not_found,
)
from app.services.repositories.paging import IndexedRow, index_row, paginate
from app.services.repositories.role_baselines import RoleBaselineLookup
from app.services.rule_engine.blast_radius import ImpactedResource


def _index_employee(employee: EmployeeSchema) -> IndexedRow[EmployeeSchema]:
    return index_row(
        employee.model_copy(), employee.id, employee.full_name, employee.email, employee.department, employee.title
    )


class InMemoryDirectoryRepository:
    def __init__(
        self,
        employees: list[EmployeeSchema],
        policy_source: ActivePolicySource,
        owned_assets: Mapping[str, list[ImpactedResource]],
    ) -> None:
        self._employees = {employee.id: _index_employee(employee) for employee in employees}
        self._role_baselines = RoleBaselineLookup(policy_source)
        self._owned_assets = dict(owned_assets)

    async def list_employees(self) -> list[EmployeeSchema]:
        return [indexed.row.model_copy() for indexed in self._employees.values()]

    async def list_employee_page(self, query: PageQuery) -> Page[EmployeeSchema]:
        return paginate(self._employees.values(), query)

    async def get_employee(self, employee_id: str) -> EmployeeSchema:
        indexed = self._employees.get(employee_id)
        if indexed is None:
            raise employee_not_found(employee_id)
        return indexed.row.model_copy()

    async def save_employee(self, employee: EmployeeSchema) -> None:
        self._employees[employee.id] = _index_employee(employee)

    async def list_job_roles(self) -> list[JobRoleSchema]:
        return self._role_baselines.list_job_roles()

    async def get_role_baseline(self, job_role: JobRoleSchema) -> frozenset[AccountPermissionSchema]:
        return self._role_baselines.get_role_baseline(job_role)

    async def list_owned_assets(self, employee_id: str) -> list[ImpactedResource]:
        return list(self._owned_assets.get(employee_id, []))


class InMemoryAccessRequestRepository:
    def __init__(self) -> None:
        self._requests: dict[str, IndexedRow[AccessRequestSchema]] = {}
        self._next_number = FIRST_REQUEST_NUMBER

    async def next_request_id(self) -> str:
        request_id = format_request_id(self._next_number)
        self._next_number += 1
        return request_id

    async def save(self, access_request: AccessRequestSchema) -> None:
        employee = access_request.employee
        self._requests[access_request.id] = index_row(
            access_request.model_copy(deep=True), access_request.id, employee.id, employee.full_name, employee.email
        )

    async def get(self, request_id: str) -> AccessRequestSchema:
        indexed = self._requests.get(request_id)
        if indexed is None:
            raise request_not_found(request_id)
        return indexed.row.model_copy(deep=True)

    async def list_page(self, query: PageQuery) -> Page[AccessRequestSchema]:
        return paginate(reversed(self._requests.values()), query)


class InMemorySnapshotRepository:
    def __init__(self) -> None:
        self._snapshots: dict[str, ExecutionSnapshot] = {}

    async def save(self, request_id: str, snapshot: ExecutionSnapshot) -> None:
        self._snapshots[request_id] = snapshot

    async def get(self, request_id: str) -> ExecutionSnapshot:
        snapshot = self._snapshots.get(request_id)
        if snapshot is None:
            raise snapshot_not_found(request_id)
        return snapshot


class InMemoryDriftAlertRepository:
    def __init__(self) -> None:
        self._alerts: dict[str, IndexedRow[DriftAlertSchema]] = {}
        self._alert_ids_by_employee: dict[str, list[str]] = {}
        self._next_number = FIRST_ALERT_NUMBER

    async def next_alert_id(self) -> str:
        alert_id = format_alert_id(self._next_number)
        self._next_number += 1
        return alert_id

    async def save(self, alert: DriftAlertSchema) -> None:
        employee = alert.employee
        if alert.id not in self._alerts:
            self._alert_ids_by_employee.setdefault(employee.id, []).append(alert.id)
        self._alerts[alert.id] = index_row(
            alert.model_copy(deep=True),
            alert.id,
            employee.id,
            employee.full_name,
            employee.email,
            alert.system,
            alert.detail,
        )

    async def get(self, alert_id: str) -> DriftAlertSchema:
        indexed = self._alerts.get(alert_id)
        if indexed is None:
            raise alert_not_found(alert_id)
        return indexed.row.model_copy(deep=True)

    async def list_open(self) -> list[DriftAlertSchema]:
        return [indexed.row.model_copy(deep=True) for indexed in self._alerts.values() if indexed.row.is_open]

    async def list_by_employee(self, employee_id: str) -> list[DriftAlertSchema]:
        return [await self.get(alert_id) for alert_id in self._alert_ids_by_employee.get(employee_id, [])]

    async def list_page(self, query: PageQuery) -> Page[DriftAlertSchema]:
        return paginate(sorted(self._alerts.values(), key=lambda indexed: not indexed.row.is_open), query)

    async def summarise_open(self) -> DriftAlertSummarySchema:
        open_alerts = [indexed.row for indexed in self._alerts.values() if indexed.row.is_open]
        return DriftAlertSummarySchema(
            open_ghost_accounts=sum(alert.kind is DriftKind.GHOST_ACCOUNT for alert in open_alerts),
            open_excess_access=sum(alert.kind is DriftKind.EXCESS_ACCESS for alert in open_alerts),
            open_critical=sum(alert.severity is Severity.CRITICAL for alert in open_alerts),
        )


class InMemoryAuditLogRepository:
    def __init__(self) -> None:
        self._entries: list[IndexedRow[AuditLogSchema]] = []

    async def append_next(self, build_entry: AuditEntryBuilder) -> AuditLogSchema:
        # No await between reading the tail and appending: atomic within the event loop.
        entry = build_entry(self._entries[-1].row if self._entries else None, len(self._entries) + 1)
        self._entries.append(
            index_row(entry, entry.id, entry.actor, entry.actor_role, entry.action, entry.request_id, entry.detail)
        )
        return entry

    async def list_page(self, query: PageQuery) -> Page[AuditLogSchema]:
        return paginate(reversed(self._entries), query)


class InMemoryAgentConfigurationRepository:
    def __init__(self, configuration: AgentConfigurationSchema) -> None:
        self._configuration = configuration

    async def get(self) -> AgentConfigurationSchema:
        return self._configuration

    async def save(self, configuration: AgentConfigurationSchema) -> None:
        self._configuration = configuration


class InMemoryAgentRunRepository:
    def __init__(self) -> None:
        self._runs: dict[str, IndexedRow[AgentRunSchema]] = {}

    async def next_run_id(self) -> str:
        return format_run_id(FIRST_RUN_NUMBER + len(self._runs))

    async def save(self, run: AgentRunSchema) -> None:
        request_ids = [item.request_id for item in run.items]
        self._runs[run.id] = index_row(run, run.id, run.message, run.created_by, *request_ids)

    async def get(self, run_id: str) -> AgentRunSchema:
        indexed = self._runs.get(run_id)
        if indexed is None:
            raise run_not_found(run_id)
        return indexed.row

    async def list_page(self, query: PageQuery, *, actor_id: str | None = None) -> Page[AgentRunSchema]:
        visible = (
            run for run in reversed(self._runs.values()) if actor_id is None or run.row.created_by_id == actor_id
        )
        return paginate(visible, query)


def cosine_similarity(first: Sequence[float], second: Sequence[float]) -> float:
    norms = math.hypot(*first) * math.hypot(*second)
    return math.fsum(a * b for a, b in zip(first, second, strict=True)) / norms if norms else 0.0


@dataclass(frozen=True)
class _IndexedPassage:
    passage: PolicyPassage
    search_key: str
    embedding: Sequence[float] | None


def _to_result(passage: PolicyPassage, score: float, method: PolicySearchMethod) -> PolicyPassageSchema:
    return PolicyPassageSchema(
        document=passage.document, heading=passage.heading, content=passage.content, score=score, method=method
    )


class InMemoryPolicyPassageIndex:
    def __init__(self) -> None:
        self._fingerprint: str | None = None
        self._passages: list[_IndexedPassage] = []

    async def get_fingerprint(self) -> str | None:
        return self._fingerprint

    async def replace(
        self, fingerprint: str, passages: Sequence[PolicyPassage], embeddings: Sequence[Sequence[float]] | None
    ) -> None:
        vectors = list(embeddings) if embeddings is not None else [None] * len(passages)
        self._passages = [
            _IndexedPassage(passage, build_passage_search_key(passage), vector)
            for passage, vector in zip(passages, vectors, strict=True)
        ]
        self._fingerprint = fingerprint

    async def search_by_embedding(self, embedding: Sequence[float], limit: int) -> list[PolicyPassageSchema]:
        scored = [
            (cosine_similarity(embedding, item.embedding), item.passage)
            for item in self._passages
            if item.embedding is not None
        ]
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [_to_result(passage, score, PolicySearchMethod.EMBEDDING) for score, passage in scored[:limit]]

    async def search_by_keyword(self, query: str, limit: int) -> list[PolicyPassageSchema]:
        words = to_query_words(query)
        scored = [(score_keyword_match(item.search_key, words), item.passage) for item in self._passages]
        matched = sorted((pair for pair in scored if pair[0] > 0), key=lambda pair: pair[0], reverse=True)
        return [_to_result(passage, score, PolicySearchMethod.KEYWORD) for score, passage in matched[:limit]]
