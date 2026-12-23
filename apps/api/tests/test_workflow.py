from collections.abc import Sequence

from app.core.enums import ImpactKind, PolicyDocument, PolicySearchMethod, RequestType, SystemType
from app.schemas.explanation import AiExplanationSchema
from app.schemas.policy_passage import PolicyPassageSchema
from app.services.ai.llm_risk_explainer import (
    RETRIEVED_PASSAGES_HEADING,
    WHOLE_CHECKLIST_HEADING,
    build_explanation_messages,
)
from app.services.ai.risk_explainer import BLAST_RADIUS_CITATION, RiskSubject, build_citations
from app.services.ai.workflow import RiskExplanationWorkflow, build_policy_query
from app.services.rule_engine.blast_radius import ImpactedResource
from app.services.rule_engine.sod import SodViolation

SUBJECT = RiskSubject(employee_name="Hoàng Gia Huy", request_type=RequestType.OFFBOARDING, is_keeping_old_access=False)
REPO = ImpactedResource(SystemType.GITHUB, ImpactKind.REPO, "acme/payments-service")
EXPLANATION = AiExplanationSchema(summary="Cần bàn giao repo.", recommendations=[], citations=[])
PASSAGE = PolicyPassageSchema(
    document=PolicyDocument.OFFBOARDING_CHECKLIST,
    heading="3. Các bước › 3.2. GitHub",
    content="Chuyển quyền admin repo trước khi thu hồi.",
    score=0.9,
    method=PolicySearchMethod.EMBEDDING,
)


class RecordingSearch:
    def __init__(self) -> None:
        self.queries: list[str] = []

    async def search(self, query: str, limit: int = 4) -> list[PolicyPassageSchema]:
        self.queries.append(query)
        return [PASSAGE]


class RecordingExplainer:
    def __init__(self) -> None:
        self.calls: list[tuple[list[SodViolation], list[ImpactedResource]]] = []
        self.passages: list[list[PolicyPassageSchema]] = []

    async def explain_risk(
        self,
        subject: RiskSubject,
        violations: list[SodViolation],
        impact: list[ImpactedResource],
        policy_passages: Sequence[PolicyPassageSchema] = (),
    ) -> AiExplanationSchema | None:
        self.calls.append((violations, impact))
        self.passages.append(list(policy_passages))
        return EXPLANATION


async def test_workflow_explains_findings_through_the_graph() -> None:
    explainer = RecordingExplainer()

    explanation = await RiskExplanationWorkflow(explainer).explain_risk(SUBJECT, [], [REPO])

    assert explanation == EXPLANATION
    assert explainer.calls == [([], [REPO])]


async def test_workflow_skips_the_explainer_without_findings() -> None:
    explainer = RecordingExplainer()

    assert await RiskExplanationWorkflow(explainer).explain_risk(SUBJECT, [], []) is None
    assert explainer.calls == []


async def test_the_workflow_hands_the_retrieved_policy_to_the_explainer() -> None:
    explainer, search = RecordingExplainer(), RecordingSearch()

    await RiskExplanationWorkflow(explainer, search).explain_risk(SUBJECT, [], [REPO])

    assert explainer.passages == [[PASSAGE]]
    assert search.queries == [build_policy_query(SUBJECT, [], [REPO])]


async def test_without_a_search_the_explainer_gets_no_passages() -> None:
    explainer = RecordingExplainer()

    await RiskExplanationWorkflow(explainer).explain_risk(SUBJECT, [], [REPO])

    assert explainer.passages == [[]]


async def test_nothing_is_retrieved_without_findings() -> None:
    explainer, search = RecordingExplainer(), RecordingSearch()

    await RiskExplanationWorkflow(explainer, search).explain_risk(SUBJECT, [], [])

    assert search.queries == []


def test_the_policy_query_names_the_request_and_the_systems() -> None:
    query = build_policy_query(SUBJECT, [], [REPO])

    assert RequestType.OFFBOARDING in query
    assert "GitHub" in query


def test_the_prompt_quotes_the_retrieved_passages_instead_of_the_whole_checklist() -> None:
    with_passages = str(build_explanation_messages(SUBJECT, [], [REPO], [PASSAGE])[0].content)
    without = str(build_explanation_messages(SUBJECT, [], [REPO])[0].content)

    assert RETRIEVED_PASSAGES_HEADING in with_passages
    assert f"[{PASSAGE.citation}]" in with_passages
    assert WHOLE_CHECKLIST_HEADING in without
    assert RETRIEVED_PASSAGES_HEADING not in without


def test_citations_add_the_retrieved_passages_once() -> None:
    citations = build_citations([], [REPO], [PASSAGE, PASSAGE])

    assert citations == [BLAST_RADIUS_CITATION, PASSAGE.citation]
