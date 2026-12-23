"""Turns rule-engine output (SoD violations, blast radius) into a plain-language explanation, citing policies.

The explainer only describes risk. It never decides a conflict, computes a diff or calls a state-mutating command.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from app.core.enums import ImpactKind, RequestType
from app.schemas.account import AccountPermissionSchema
from app.schemas.explanation import AiExplanationSchema
from app.schemas.policy_passage import PolicyPassageSchema
from app.services.labels import SYSTEM_LABELS
from app.services.rule_engine.blast_radius import ImpactedResource
from app.services.rule_engine.sod import SodViolation

SOD_POLICY_FILE = "sod-rules.md"
OFFBOARDING_POLICY_FILE = "offboarding-checklist.md"
BLAST_RADIUS_CITATION = f"{OFFBOARDING_POLICY_FILE} § 2. Blast Radius"

_HANDOVER_STEPS: dict[ImpactKind, str] = {
    ImpactKind.REPO: "Chuyển quyền admin repo",
    ImpactKind.PULL_REQUEST: "Gán lại hoặc đóng PR",
    ImpactKind.TICKET: "Gán lại ticket",
    ImpactKind.DRIVE: "Chuyển quyền sở hữu Drive",
    ImpactKind.CALENDAR: "Chuyển organizer lịch họp",
    ImpactKind.ERP_DOCUMENT: "Chuyển chứng từ cho người thay thế",
}


@dataclass(frozen=True)
class RiskSubject:
    """Who and what the dry-run is about; context for the wording only."""

    employee_name: str
    request_type: RequestType
    is_keeping_old_access: bool


class RiskExplainer(Protocol):
    async def explain_risk(
        self,
        subject: RiskSubject,
        violations: list[SodViolation],
        impact: list[ImpactedResource],
        policy_passages: Sequence[PolicyPassageSchema] = (),
    ) -> AiExplanationSchema | None:
        """`policy_passages`: the policy text retrieved for these findings, to ground the wording; may be empty."""
        ...


def describe_permission(permission: AccountPermissionSchema) -> str:
    return f"{SYSTEM_LABELS[permission.system]} · {permission.resource}: {permission.permission}"


def build_citations(
    violations: list[SodViolation],
    impact: list[ImpactedResource],
    policy_passages: Sequence[PolicyPassageSchema] = (),
) -> list[str]:
    """Citations come from the rule engine's findings and the retrieved passages, never from the LLM."""
    citations = [f"{SOD_POLICY_FILE} § {violation.rule_id}" for violation in violations]
    if impact:
        citations.append(BLAST_RADIUS_CITATION)
    citations += [passage.citation for passage in policy_passages]
    return list(dict.fromkeys(citations))


def build_handover_recommendations(impact: list[ImpactedResource]) -> list[str]:
    return [f"{_HANDOVER_STEPS[item.kind]}: {item.name} ({SYSTEM_LABELS[item.system]})." for item in impact]


class TemplateRiskExplainer:
    """Deterministic wording built from the policy texts. Used when no LLM is configured, and as LLM fallback.

    Its sentences come from the rules themselves, so it has no use for retrieved passages.
    """

    async def explain_risk(
        self,
        subject: RiskSubject,
        violations: list[SodViolation],
        impact: list[ImpactedResource],
        policy_passages: Sequence[PolicyPassageSchema] = (),
    ) -> AiExplanationSchema | None:
        if not violations and not impact:
            return None
        paragraphs = [self._describe_violation(subject, violation) for violation in violations]
        recommendations = [violation.remediation for violation in violations]
        if impact:
            paragraphs.append(
                f"Việc thu hồi ảnh hưởng {len(impact)} tài nguyên đang do {subject.employee_name} sở hữu hoặc "
                "phụ trách; cần bàn giao trước khi khóa tài khoản để tránh gián đoạn."
            )
            recommendations.extend(build_handover_recommendations(impact))
        return AiExplanationSchema(
            summary="\n\n".join(paragraphs),
            recommendations=recommendations,
            citations=build_citations(violations, impact),
        )

    def _describe_violation(self, subject: RiskSubject, violation: SodViolation) -> str:
        first, second = violation.conflicting
        cause = (
            " Xung đột phát sinh vì yêu cầu chọn giữ quyền vai trò cũ trong thời gian bàn giao."
            if subject.is_keeping_old_access
            else ""
        )
        return (
            f"{violation.rule_id} ({violation.severity}): sau khi thực thi, {subject.employee_name} sẽ đồng thời có "
            f'"{describe_permission(first)}" và "{describe_permission(second)}". {violation.risk}{cause}'
        )
