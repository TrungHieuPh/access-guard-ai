"""Builder pattern: assembles the dry-run report piece by piece (diff, blast radius, SoD, AI summary)."""

from dataclasses import dataclass
from typing import Self

from app.schemas.account import PlannedChangeSchema
from app.schemas.explanation import AiExplanationSchema
from app.services.rule_engine.blast_radius import ImpactedResource
from app.services.rule_engine.sod import SodViolation


@dataclass(frozen=True)
class DryRunReport:
    changes: tuple[PlannedChangeSchema, ...]
    blast_radius: tuple[ImpactedResource, ...]
    sod_violations: tuple[SodViolation, ...]
    ai_explanation: AiExplanationSchema | None

    @property
    def has_blocking_sod_conflict(self) -> bool:
        return any(violation.is_blocking for violation in self.sod_violations)


class DryRunReportBuilder:
    def __init__(self) -> None:
        self._changes: list[PlannedChangeSchema] = []
        self._blast_radius: list[ImpactedResource] = []
        self._sod_violations: list[SodViolation] = []
        self._ai_explanation: AiExplanationSchema | None = None

    def with_changes(self, changes: list[PlannedChangeSchema]) -> Self:
        self._changes = list(changes)
        return self

    def with_blast_radius(self, impacted: list[ImpactedResource]) -> Self:
        self._blast_radius = list(impacted)
        return self

    def with_sod_violations(self, violations: list[SodViolation]) -> Self:
        self._sod_violations = list(violations)
        return self

    def with_ai_explanation(self, explanation: AiExplanationSchema | None) -> Self:
        self._ai_explanation = explanation
        return self

    def build(self) -> DryRunReport:
        return DryRunReport(
            changes=tuple(self._changes),
            blast_radius=tuple(self._blast_radius),
            sod_violations=tuple(self._sod_violations),
            ai_explanation=self._ai_explanation,
        )
