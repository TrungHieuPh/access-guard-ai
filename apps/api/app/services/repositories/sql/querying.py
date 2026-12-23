"""Upsert, search and paging shared by the PostgreSQL repositories."""

from collections.abc import Callable, Mapping
from typing import Any

from sqlalchemy import ColumnElement, Select, Sequence, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.core.database import Base
from app.schemas.page import Page, PageQuery
from app.services.repositories.paging import to_search_words


async def upsert(session: AsyncSession, table: type[Base], key: str, values: Mapping[str, Any]) -> None:
    """Insert the row, or overwrite every given column of the row with the same key."""
    statement = insert(table).values(**values)
    changed_columns = {column: statement.excluded[column] for column in values if column != key}
    await session.execute(statement.on_conflict_do_update(index_elements=[key], set_=changed_columns))


async def next_number(session: AsyncSession, sequence: Sequence) -> int:
    """Taken even if the caller never saves the record: ids may skip a number, never repeat one."""
    number = await session.scalar(select(sequence.next_value()))
    if number is None:
        raise RuntimeError(f"Sequence {sequence.name} returned no value")
    return int(number)


def build_search_filter(search_key: InstrumentedAttribute[str], search: str) -> list[ColumnElement[bool]]:
    """Every word must occur in the row's search key, as in the in-memory search."""
    return [search_key.contains(word, autoescape=True) for word in to_search_words(search)]


async def fetch_page[RowT: Base, ItemT](
    session: AsyncSession,
    statement: Select[RowT],
    query: PageQuery,
    search_key: InstrumentedAttribute[str],
    order_by: tuple[ColumnElement[Any] | InstrumentedAttribute[Any], ...],
    to_item: Callable[[RowT], ItemT],
) -> Page[ItemT]:
    filtered = statement.where(*build_search_filter(search_key, query.search))
    total = await session.scalar(select(func.count()).select_from(filtered.subquery()))
    rows = await session.scalars(filtered.order_by(*order_by).limit(query.limit).offset(query.offset))
    return Page(items=[to_item(row) for row in rows], total=total or 0, limit=query.limit, offset=query.offset)
