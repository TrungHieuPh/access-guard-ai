"""Paging contract of every list endpoint. Keep in step with Page and PageQuery in apps/web/src/lib/types.ts."""

from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

DEFAULT_PAGE_LIMIT = 20
MAX_PAGE_LIMIT = 100
MAX_SEARCH_LENGTH = 100


class PageQuery(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    limit: int = Field(default=DEFAULT_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT)
    offset: int = Field(default=0, ge=0)
    search: str = Field(default="", max_length=MAX_SEARCH_LENGTH)
    """Every word must occur in the row. Case, diacritics and underscores do not matter."""


class Page[T](BaseModel):
    items: list[T]
    total: int
    """Rows that match the search, on all pages together."""
    limit: int
    offset: int


PageParams = Annotated[PageQuery, Query()]
