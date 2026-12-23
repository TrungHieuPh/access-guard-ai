"""Search and paging for the in-memory and file stores. The SQL stores reuse the search key with an index and LIMIT."""

from collections.abc import Iterable
from dataclasses import dataclass

from pydantic import BaseModel

from app.core.text import normalise_text
from app.schemas.page import Page, PageQuery


def _to_search_key(text: str) -> str:
    return normalise_text(text.replace("_", " "))


def build_search_key(*searchable_values: object) -> str:
    """What a row is searched by. Built once per save, by every storage backend alike."""
    return _to_search_key(" ".join(str(value) for value in searchable_values if value is not None))


def to_search_words(search: str) -> list[str]:
    """A row matches when every one of these words occurs in its search key."""
    return _to_search_key(search).split()


@dataclass(frozen=True)
class IndexedRow[T: BaseModel]:
    """The search key is built once per save, not once per search."""

    row: T
    search_key: str


def index_row[T: BaseModel](row: T, *searchable_values: object) -> IndexedRow[T]:
    return IndexedRow(row, build_search_key(*searchable_values))


def paginate[T: BaseModel](rows: Iterable[IndexedRow[T]], query: PageQuery) -> Page[T]:
    """Only the rows of the requested page are copied."""
    words = to_search_words(query.search)
    matches = [row for row in rows if all(word in row.search_key for word in words)] if words else list(rows)
    selected = matches[query.offset : query.offset + query.limit]
    items = [match.row.model_copy(deep=True) for match in selected]
    return Page(items=items, total=len(matches), limit=query.limit, offset=query.offset)
