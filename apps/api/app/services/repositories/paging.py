"""Search and paging for the in-memory and file stores. A database does the same with an index, LIMIT and OFFSET."""

from collections.abc import Iterable
from dataclasses import dataclass

from pydantic import BaseModel

from app.core.text import normalise_text
from app.schemas.page import Page, PageQuery


def _to_search_key(text: str) -> str:
    return normalise_text(text.replace("_", " "))


@dataclass(frozen=True)
class IndexedRow[T: BaseModel]:
    """The search key is built once per save, not once per search."""

    row: T
    search_key: str


def index_row[T: BaseModel](row: T, *searchable_values: object) -> IndexedRow[T]:
    return IndexedRow(row, _to_search_key(" ".join(str(value) for value in searchable_values if value is not None)))


def paginate[T: BaseModel](rows: Iterable[IndexedRow[T]], query: PageQuery) -> Page[T]:
    """Only the rows of the requested page are copied."""
    words = _to_search_key(query.search).split()
    matches = [row for row in rows if all(word in row.search_key for word in words)] if words else list(rows)
    selected = matches[query.offset : query.offset + query.limit]
    items = [match.row.model_copy(deep=True) for match in selected]
    return Page(items=items, total=len(matches), limit=query.limit, offset=query.offset)
