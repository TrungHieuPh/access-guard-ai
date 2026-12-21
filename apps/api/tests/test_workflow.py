from app.core.enums import ImpactKind, RequestType, SystemType
from app.schemas.explanation import AiExplanationSchema
from app.services.ai.risk_explainer import RiskSubject
from app.services.ai.workflow import RiskExplanationWorkflow
from app.services.rule_engine.blast_radius import ImpactedResource
from app.services.rule_engine.sod import SodViolation

SUBJECT = RiskSubject(employee_name="Hoàng Gia Huy", request_type=RequestType.OFFBOARDING, is_keeping_old_access=False)
REPO = ImpactedResource(SystemType.GITHUB, ImpactKind.REPO, "acme/payments-service")
EXPLANATION = AiExplanationSchema(summary="Cần bàn giao repo.", recommendations=[], citations=[])


class RecordingExplainer:
    def __init__(self) -> None:
        self.calls: list[tuple[list[SodViolation], list[ImpactedResource]]] = []

    async def explain_risk(
        self, subject: RiskSubject, violations: list[SodViolation], impact: list[ImpactedResource]
    ) -> AiExplanationSchema | None:
        self.calls.append((violations, impact))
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
