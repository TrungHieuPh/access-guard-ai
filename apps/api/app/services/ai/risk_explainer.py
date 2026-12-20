"""Turns rule-engine output (SoD violations, blast radius) into a plain-language explanation, citing policies.

The explainer only describes risk. It never decides a conflict, computes a diff or calls a state-mutating command.
"""

from dataclasses import dataclass
from typing import Protocol

from app.core.enums import ImpactKind, RequestType, SystemType
from app.schemas.account import AccountPermissionSchema
from app.schemas.explanation import AiExplanationSchema
from app.services.rule_engine.blast_radius import ImpactedResource
from app.services.rule_engine.sod import SodViolation, find_sod_rule

SOD_POLICY_FILE = "sod-rules.md"
OFFBOARDING_POLICY_FILE = "offboarding-checklist.md"
BLAST_RADIUS_CITATION = f"{OFFBOARDING_POLICY_FILE} § 2. Blast Radius"

SYSTEM_LABELS: dict[SystemType, str] = {
    SystemType.GOOGLE_WORKSPACE: "Google Workspace",
    SystemType.GITHUB: "GitHub",
    SystemType.JIRA: "Jira",
    SystemType.ERP: "ERP",
}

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
        self, subject: RiskSubject, violations: list[SodViolation], impact: list[ImpactedResource]
    ) -> AiExplanationSchema | None: ...


def describe_permission(permission: AccountPermissionSchema) -> str:
    return f"{SYSTEM_LABELS[permission.system]} · {permission.resource}: {permission.permission}"


def build_citations(violations: list[SodViolation], impact: list[ImpactedResource]) -> list[str]:
    """Citations come from the rule engine's findings, never from the LLM, so they cannot be invented."""
    citations = [f"{SOD_POLICY_FILE} § {violation.rule_id}" for violation in violations]
    if impact:
        citations.append(BLAST_RADIUS_CITATION)
    return citations


def build_handover_recommendations(impact: list[ImpactedResource]) -> list[str]:
    return [f"{_HANDOVER_STEPS[item.kind]}: {item.name} ({SYSTEM_LABELS[item.system]})." for item in impact]


class TemplateRiskExplainer:
    """Deterministic wording built from the policy texts. Used when no LLM is configured, and as LLM fallback."""

    async def explain_risk(
        self, subject: RiskSubject, violations: list[SodViolation], impact: list[ImpactedResource]
    ) -> AiExplanationSchema | None:
        if not violations and not impact:
            return None
        paragraphs = [self._describe_violation(subject, violation) for violation in violations]
        recommendations = [rule.remediation for v in violations if (rule := find_sod_rule(v.rule_id)) is not None]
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
        rule = find_sod_rule(violation.rule_id)
        risk = f" {rule.risk}" if rule is not None else ""
        cause = (
            " Xung đột phát sinh vì yêu cầu chọn giữ quyền vai trò cũ trong thời gian bàn giao."
            if subject.is_keeping_old_access
            else ""
        )
        return (
            f"{violation.rule_id} ({violation.severity}): sau khi thực thi, {subject.employee_name} sẽ đồng thời có "
            f'"{describe_permission(first)}" và "{describe_permission(second)}".{risk}{cause}'
        )
