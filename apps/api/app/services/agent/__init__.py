"""Access agent: understands a free-text HR request, investigates with read-only tools, drafts a request.

The planner (LLM or rule-based) only proposes. AgentService re-checks every proposal with the rule engine and can
create nothing more than a DRAFT; submitting, approving, executing and rolling back stay with people.
"""
