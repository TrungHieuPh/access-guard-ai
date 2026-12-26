"""LLM-backed risk explainer. It rewords findings the rule engine already produced; it decides nothing."""

import json
import logging
from collections.abc import Sequence
from typing import Protocol

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from openai import OpenAIError
from pydantic import BaseModel, Field, ValidationError

from app.core.config import Settings
from app.schemas.explanation import AiExplanationSchema
from app.schemas.policy_passage import PolicyPassageSchema
from app.services.ai.policy_loader import read_policy_text
from app.services.ai.risk_explainer import (
    OFFBOARDING_POLICY_FILE,
    RiskExplainer,
    RiskSubject,
    TemplateRiskExplainer,
    build_citations,
    describe_permission,
)
from app.services.rule_engine.blast_radius import ImpactedResource
from app.services.rule_engine.sod import SodViolation

logger = logging.getLogger(__name__)

LLM_TIMEOUT_SECONDS = 12
LLM_MAX_RETRIES = 1

_SYSTEM_PROMPT = """Bạn là trợ lý giải thích rủi ro cấp quyền IT cho người duyệt (IT Admin).
Rule Engine đã xác định xong các xung đột SoD và tài nguyên bị ảnh hưởng; danh sách đó là sự thật duy nhất.
Nhiệm vụ của bạn chỉ là GIẢI THÍCH bằng tiếng Việt, ngắn gọn, dựa trên dữ liệu được cung cấp và chính sách bên dưới
(risk và remediation là lời văn chính thức của luật đang hiệu lực):
- Không thêm, bớt hay đổi mức độ của bất kỳ xung đột nào. Không kết luận nên duyệt hay từ chối.
- summary: 1 đoạn cho mỗi xung đột (nêu mã luật, hai quyền xung đột, vì sao nguy hiểm), 1 đoạn về tài nguyên bị
  ảnh hưởng nếu có. Các đoạn cách nhau bằng một dòng trống.
- recommendations: các bước xử lý cụ thể, mỗi bước một câu, chỉ dựa trên chính sách và dữ liệu được cung cấp.

# {policy_heading}
{policy_text}"""
WHOLE_CHECKLIST_HEADING = "Checklist offboarding"
RETRIEVED_PASSAGES_HEADING = "Trích đoạn chính sách liên quan"
PASSAGE_SEPARATOR = "\n\n"


def build_policy_context(policy_passages: Sequence[PolicyPassageSchema]) -> tuple[str, str]:
    """The retrieved passages, each under its citation; the whole offboarding checklist when none was retrieved."""
    if not policy_passages:
        return WHOLE_CHECKLIST_HEADING, read_policy_text(OFFBOARDING_POLICY_FILE)
    text = PASSAGE_SEPARATOR.join(f"[{passage.citation}]\n{passage.content}" for passage in policy_passages)
    return RETRIEVED_PASSAGES_HEADING, text


class LlmExplanationDraft(BaseModel):
    """What the LLM may write. Citations are deliberately absent: they come from the rule engine."""

    summary: str = Field(description="Giải thích rủi ro bằng tiếng Việt")
    recommendations: list[str] = Field(description="Các bước xử lý đề xuất")


class ExplanationModel(Protocol):
    # Positional-only: LangChain names this parameter `input`.
    async def ainvoke(self, messages: list[BaseMessage], /) -> object: ...


def build_explanation_messages(
    subject: RiskSubject,
    violations: list[SodViolation],
    impact: list[ImpactedResource],
    policy_passages: Sequence[PolicyPassageSchema] = (),
) -> list[BaseMessage]:
    facts = {
        "employee": subject.employee_name,
        "request_type": subject.request_type,
        "keeps_old_access_for_handover": subject.is_keeping_old_access,
        "sod_violations": [
            {
                "rule_id": violation.rule_id,
                "severity": violation.severity,
                "title": violation.title,
                "risk": violation.risk,
                "remediation": violation.remediation,
                "conflicting": [describe_permission(permission) for permission in violation.conflicting],
            }
            for violation in violations
        ],
        "impacted_resources": [
            {"system": item.system, "kind": item.kind, "name": item.name, "detail": item.detail} for item in impact
        ],
    }
    policy_heading, policy_text = build_policy_context(policy_passages)
    system_prompt = _SYSTEM_PROMPT.format(policy_heading=policy_heading, policy_text=policy_text)
    return [SystemMessage(system_prompt), HumanMessage(json.dumps(facts, ensure_ascii=False, indent=2))]


class LlmRiskExplainer:
    def __init__(self, model: ExplanationModel, fallback: RiskExplainer) -> None:
        self._model = model
        self._fallback = fallback

    async def explain_risk(
        self,
        subject: RiskSubject,
        violations: list[SodViolation],
        impact: list[ImpactedResource],
        policy_passages: Sequence[PolicyPassageSchema] = (),
    ) -> AiExplanationSchema | None:
        if not violations and not impact:
            return None
        try:
            messages = build_explanation_messages(subject, violations, impact, policy_passages)
            raw_draft = await self._model.ainvoke(messages)
            draft = LlmExplanationDraft.model_validate(raw_draft)
        except (OpenAIError, ValidationError, ValueError, TimeoutError) as error:
            # The explanation is advisory: a dry-run must still succeed when the LLM is down.
            logger.warning("LLM risk explanation failed, using the template explainer: %s", error)
            return await self._fallback.explain_risk(subject, violations, impact)
        return AiExplanationSchema(
            summary=draft.summary,
            recommendations=draft.recommendations,
            citations=build_citations(violations, impact, policy_passages),
        )


def build_risk_explainer(settings: Settings) -> RiskExplainer:
    """Template explainer without an API key; otherwise the LLM with the template as its fallback."""
    template_explainer = TemplateRiskExplainer()
    if not settings.openai_api_key:
        return template_explainer
    chat_model = ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.openai_api_key,
        temperature=0,
        timeout=LLM_TIMEOUT_SECONDS,
        max_retries=LLM_MAX_RETRIES,
    )
    return LlmRiskExplainer(chat_model.with_structured_output(LlmExplanationDraft), template_explainer)
