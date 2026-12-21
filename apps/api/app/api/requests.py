"""Access-request routes. They only translate HTTP <-> facade calls; every rule lives behind the facade."""

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentActor, Facade, RequestBatches, get_current_actor
from app.schemas.page import Page, PageParams
from app.schemas.request import AccessRequestSchema, CreateRequestInput
from app.schemas.request_batch import RequestBatchInput, RequestBatchResultSchema

router = APIRouter(prefix="/requests", tags=["requests"], dependencies=[Depends(get_current_actor)])


@router.get("")
async def list_requests(facade: Facade, query: PageParams) -> Page[AccessRequestSchema]:
    return await facade.list_requests(query)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_request(request_input: CreateRequestInput, facade: Facade, actor: CurrentActor) -> AccessRequestSchema:
    return await facade.create_request(request_input, actor=actor)


# Declared before the "/{request_id}/..." routes: "batch" is not a request id.
@router.post("/batch/submit")
async def submit_batch(
    batch: RequestBatchInput, batches: RequestBatches, actor: CurrentActor
) -> list[RequestBatchResultSchema]:
    return await batches.submit(batch.request_ids, actor=actor)


@router.post("/batch/approve")
async def approve_batch(
    batch: RequestBatchInput, batches: RequestBatches, actor: CurrentActor
) -> list[RequestBatchResultSchema]:
    return await batches.approve(batch.request_ids, actor=actor)


@router.get("/{request_id}")
async def get_request(request_id: str, facade: Facade) -> AccessRequestSchema:
    return await facade.get_request(request_id)


@router.post("/{request_id}/dry-run")
async def run_dry_run(request_id: str, facade: Facade, actor: CurrentActor) -> AccessRequestSchema:
    return await facade.preview_dry_run(request_id, actor=actor)


@router.post("/{request_id}/submit")
async def submit_for_approval(request_id: str, facade: Facade, actor: CurrentActor) -> AccessRequestSchema:
    return await facade.submit_request(request_id, actor=actor)


@router.post("/{request_id}/approve")
async def approve_and_execute(request_id: str, facade: Facade, actor: CurrentActor) -> AccessRequestSchema:
    return await facade.approve_and_execute(request_id, actor=actor)


@router.post("/{request_id}/reject")
async def reject_request(request_id: str, facade: Facade, actor: CurrentActor) -> AccessRequestSchema:
    return await facade.reject_request(request_id, actor=actor)


@router.post("/{request_id}/rollback")
async def rollback_request(request_id: str, facade: Facade, actor: CurrentActor) -> AccessRequestSchema:
    return await facade.rollback_request(request_id, actor=actor)
