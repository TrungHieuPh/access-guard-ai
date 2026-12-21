"""Access rules: read them, draft a change, preview its impact, and have a second person approve it."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentActor, Policy, get_current_actor
from app.schemas.policy_version import (
    ApprovePolicyInput,
    PolicyImpactSchema,
    PolicyNoteInput,
    PolicyOverviewSchema,
    PolicyRevisionInput,
    PolicyVersionSchema,
    PolicyVersionSummarySchema,
    SavePolicyDraftInput,
)

DEFAULT_VERSION_LIMIT = 50
MAX_VERSION_LIMIT = 100

router = APIRouter(prefix="/policy", tags=["policy"], dependencies=[Depends(get_current_actor)])


@router.get("")
async def get_policy_overview(policy: Policy, actor: CurrentActor) -> PolicyOverviewSchema:
    return await policy.get_overview(actor=actor)


@router.get("/versions")
async def list_policy_versions(
    policy: Policy, limit: Annotated[int, Query(ge=1, le=MAX_VERSION_LIMIT)] = DEFAULT_VERSION_LIMIT
) -> list[PolicyVersionSummarySchema]:
    return await policy.list_versions(limit=limit)


@router.get("/versions/{number}")
async def get_policy_version(number: int, policy: Policy) -> PolicyVersionSchema:
    return await policy.get_version(number)


@router.get("/versions/{number}/impact")
async def preview_policy_impact(number: int, policy: Policy) -> PolicyImpactSchema:
    return await policy.preview_impact(number)


@router.put("/draft")
async def save_policy_draft(body: SavePolicyDraftInput, policy: Policy, actor: CurrentActor) -> PolicyVersionSchema:
    return await policy.save_draft(policy=body.policy, expected_revision=body.expected_revision, actor=actor)


@router.post("/versions/{number}/restore")
async def restore_policy_version(number: int, policy: Policy, actor: CurrentActor) -> PolicyVersionSchema:
    return await policy.restore_version(number=number, actor=actor)


@router.post("/versions/{number}/submit")
async def submit_policy_version(
    number: int, body: PolicyNoteInput, policy: Policy, actor: CurrentActor
) -> PolicyVersionSchema:
    return await policy.submit(number=number, expected_revision=body.expected_revision, note=body.note, actor=actor)


@router.post("/versions/{number}/withdraw")
async def withdraw_policy_version(
    number: int, body: PolicyRevisionInput, policy: Policy, actor: CurrentActor
) -> PolicyVersionSchema:
    return await policy.withdraw(number=number, expected_revision=body.expected_revision, actor=actor)


@router.post("/versions/{number}/discard")
async def discard_policy_version(
    number: int, body: PolicyRevisionInput, policy: Policy, actor: CurrentActor
) -> PolicyVersionSchema:
    return await policy.discard(number=number, expected_revision=body.expected_revision, actor=actor)


@router.post("/versions/{number}/approve")
async def approve_policy_version(
    number: int, body: ApprovePolicyInput, policy: Policy, actor: CurrentActor
) -> PolicyVersionSchema:
    return await policy.approve(number=number, expected_revision=body.expected_revision, note=body.note, actor=actor)


@router.post("/versions/{number}/reject")
async def reject_policy_version(
    number: int, body: PolicyNoteInput, policy: Policy, actor: CurrentActor
) -> PolicyVersionSchema:
    return await policy.reject(number=number, expected_revision=body.expected_revision, note=body.note, actor=actor)
