"""Access agent routes: run it on a free-text request and manage it."""

from fastapi import APIRouter, Depends, status

from app.api.deps import Agent, CurrentActor, get_current_actor
from app.schemas.agent import (
    AgentConfigurationSchema,
    AgentOverviewSchema,
    AgentRunInput,
    AgentRunSchema,
    ResolveRunItemInput,
    UpdateAgentConfigurationInput,
)
from app.schemas.page import Page, PageParams

router = APIRouter(prefix="/agent", tags=["agent"], dependencies=[Depends(get_current_actor)])


@router.get("")
async def get_agent_overview(agent: Agent) -> AgentOverviewSchema:
    return await agent.get_overview()


@router.put("/configuration")
async def update_agent_configuration(
    changes: UpdateAgentConfigurationInput, agent: Agent, actor: CurrentActor
) -> AgentConfigurationSchema:
    return await agent.update_configuration(changes=changes, actor=actor)


@router.get("/runs")
async def list_agent_runs(agent: Agent, actor: CurrentActor, query: PageParams) -> Page[AgentRunSchema]:
    return await agent.list_runs(query, actor=actor)


@router.post("/runs", status_code=status.HTTP_201_CREATED)
async def run_agent(run_input: AgentRunInput, agent: Agent, actor: CurrentActor) -> AgentRunSchema:
    return await agent.run(run_input.message, actor=actor)


@router.post("/runs/{run_id}/items/{position}/resolve")
async def resolve_run_item(
    run_id: str, position: int, answer: ResolveRunItemInput, agent: Agent, actor: CurrentActor
) -> AgentRunSchema:
    return await agent.resolve_item(run_id, position, answer, actor=actor)
