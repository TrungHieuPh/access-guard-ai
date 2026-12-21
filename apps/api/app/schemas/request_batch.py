"""API contract for acting on several requests at once. Each request keeps its own result."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

MAX_BATCH_SIZE = 50


def _drop_duplicates(request_ids: list[str]) -> list[str]:
    return list(dict.fromkeys(request_ids))


class RequestBatchInput(BaseModel):
    request_ids: Annotated[list[str], Field(min_length=1, max_length=MAX_BATCH_SIZE), AfterValidator(_drop_duplicates)]


class RequestBatchResultSchema(BaseModel):
    request_id: str
    is_successful: bool
    error: str | None = None
    """Why this request was left as it is."""
