"""Access agent routes: run it on a free-text request and manage it."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import Agent, CurrentActor, get_current_actor
from app.schemas.agent import (
    AgentConfigurationSchema,
    AgentOverviewSchema,
    AgentRunInput,
    AgentRunSchema,
    UpdateAgentConfigurationInput,
)

DEFAULT_RUN_LIMIT = 50
MAX_RUN_LIMIT = 100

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
async def list_agent_runs(
    agent: Agent, actor: CurrentActor, limit: Annotated[int, Query(ge=1, le=MAX_RUN_LIMIT)] = DEFAULT_RUN_LIMIT
) -> list[AgentRunSchema]:
    return await agent.list_runs(actor=actor, limit=limit)


@router.post("/runs", status_code=status.HTTP_201_CREATED)
async def run_agent(run_input: AgentRunInput, agent: Agent, actor: CurrentActor) -> AgentRunSchema:
    return await agent.run(run_input.message, actor=actor)
