"""LangGraph workflow for the AI part of a dry-run: route on findings -> explain risk -> stop at HITL.

The graph only produces an explanation. It has no node that approves, executes or decides a conflict:
the rule engine has already produced the findings, and the next step is always a human (IT_ADMIN) decision.
Policy retrieval happens inside the explainer today (whole policy text); a pgvector retrieval node goes in
front of `explain_risk` once load_policies is implemented.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.schemas.explanation import AiExplanationSchema
from app.services.ai.risk_explainer import RiskExplainer, RiskSubject
from app.services.rule_engine.blast_radius import ImpactedResource
from app.services.rule_engine.sod import SodViolation

EXPLAIN_RISK_NODE = "explain_risk"


class RiskExplanationState(TypedDict):
    subject: RiskSubject
    violations: list[SodViolation]
    impact: list[ImpactedResource]
    explanation: AiExplanationSchema | None


def route_on_findings(state: RiskExplanationState) -> str:
    """Nothing to explain when the rule engine found no conflict and no impacted resource."""
    return EXPLAIN_RISK_NODE if state["violations"] or state["impact"] else END


def build_workflow(explainer: RiskExplainer) -> CompiledStateGraph:
    async def explain_risk(state: RiskExplanationState) -> dict[str, AiExplanationSchema | None]:
        explanation = await explainer.explain_risk(state["subject"], state["violations"], state["impact"])
        return {"explanation": explanation}

    graph = StateGraph(RiskExplanationState)
    graph.add_node(EXPLAIN_RISK_NODE, explain_risk)
    graph.add_conditional_edges(START, route_on_findings, {EXPLAIN_RISK_NODE: EXPLAIN_RISK_NODE, END: END})
    graph.add_edge(EXPLAIN_RISK_NODE, END)  # END = hand over to the human reviewer (HITL)
    return graph.compile()


class RiskExplanationWorkflow:
    """A RiskExplainer that runs through the LangGraph workflow, so the facade does not know about LangGraph."""

    def __init__(self, explainer: RiskExplainer) -> None:
        self._graph = build_workflow(explainer)

    async def explain_risk(
        self, subject: RiskSubject, violations: list[SodViolation], impact: list[ImpactedResource]
    ) -> AiExplanationSchema | None:
        initial: RiskExplanationState = {
            "subject": subject,
            "violations": violations,
            "impact": impact,
            "explanation": None,
        }
        final_state = await self._graph.ainvoke(initial)
        return final_state["explanation"]
