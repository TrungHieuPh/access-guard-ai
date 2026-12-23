"""LangGraph workflow for the AI part of a dry-run: findings -> retrieve policy -> explain risk -> stop at HITL.

The graph only produces an explanation. It has no node that approves, executes or decides a conflict:
the rule engine has already produced the findings, and the next step is always a human (IT_ADMIN) decision.
`retrieve_policy` finds the policy passages about those findings (pgvector, or words without embeddings) so the
explanation cites the rules in force instead of reading every policy document whole.
"""

from collections.abc import Sequence
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.schemas.explanation import AiExplanationSchema
from app.schemas.policy_passage import PolicyPassageSchema
from app.services.ai.risk_explainer import RiskExplainer, RiskSubject
from app.services.labels import SYSTEM_LABELS
from app.services.policy.search import PolicySearch
from app.services.rule_engine.blast_radius import ImpactedResource
from app.services.rule_engine.sod import SodViolation

RETRIEVE_POLICY_NODE = "retrieve_policy"
EXPLAIN_RISK_NODE = "explain_risk"
QUERY_PART_SEPARATOR = "\n"


class RiskExplanationState(TypedDict):
    subject: RiskSubject
    violations: list[SodViolation]
    impact: list[ImpactedResource]
    policy_passages: list[PolicyPassageSchema]
    explanation: AiExplanationSchema | None


def route_on_findings(state: RiskExplanationState) -> str:
    """Nothing to explain when the rule engine found no conflict and no impacted resource."""
    return RETRIEVE_POLICY_NODE if state["violations"] or state["impact"] else END


def build_policy_query(
    subject: RiskSubject, violations: Sequence[SodViolation], impact: Sequence[ImpactedResource]
) -> str:
    """What the findings are about, in the words the policies use: rule ids and titles, request type, systems."""
    parts = [f"{violation.rule_id} {violation.title}" for violation in violations]
    parts.append(subject.request_type)
    parts += sorted({f"{SYSTEM_LABELS[item.system]} {item.kind}" for item in impact})
    return QUERY_PART_SEPARATOR.join(parts)


def build_workflow(explainer: RiskExplainer, policy_search: PolicySearch | None) -> CompiledStateGraph:
    async def retrieve_policy(state: RiskExplanationState) -> dict[str, list[PolicyPassageSchema]]:
        if policy_search is None:
            return {"policy_passages": []}
        query = build_policy_query(state["subject"], state["violations"], state["impact"])
        return {"policy_passages": await policy_search.search(query)}

    async def explain_risk(state: RiskExplanationState) -> dict[str, AiExplanationSchema | None]:
        explanation = await explainer.explain_risk(
            state["subject"], state["violations"], state["impact"], state["policy_passages"]
        )
        return {"explanation": explanation}

    graph = StateGraph(RiskExplanationState)
    graph.add_node(RETRIEVE_POLICY_NODE, retrieve_policy)
    graph.add_node(EXPLAIN_RISK_NODE, explain_risk)
    graph.add_conditional_edges(START, route_on_findings, {RETRIEVE_POLICY_NODE: RETRIEVE_POLICY_NODE, END: END})
    graph.add_edge(RETRIEVE_POLICY_NODE, EXPLAIN_RISK_NODE)
    graph.add_edge(EXPLAIN_RISK_NODE, END)  # END = hand over to the human reviewer (HITL)
    return graph.compile()


class RiskExplanationWorkflow:
    """A RiskExplainer that runs through the LangGraph workflow, so the facade does not know about LangGraph.

    Without a policy search the explainer gets no passages and falls back to its own policy text.
    """

    def __init__(self, explainer: RiskExplainer, policy_search: PolicySearch | None = None) -> None:
        self._graph = build_workflow(explainer, policy_search)

    async def explain_risk(
        self,
        subject: RiskSubject,
        violations: list[SodViolation],
        impact: list[ImpactedResource],
        policy_passages: Sequence[PolicyPassageSchema] = (),
    ) -> AiExplanationSchema | None:
        """Passages given here are ignored: the workflow retrieves its own for the findings."""
        initial: RiskExplanationState = {
            "subject": subject,
            "violations": violations,
            "impact": impact,
            "policy_passages": [],
            "explanation": None,
        }
        final_state = await self._graph.ainvoke(initial)
        return final_state["explanation"]
