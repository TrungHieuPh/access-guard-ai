"""The policy passages in PostgreSQL: pgvector for search by meaning, the trigram-indexed search key for words."""

from collections.abc import Sequence

from sqlalchemy import Float, case, cast, delete, func, literal, select
from sqlalchemy.sql.elements import ColumnElement

from app.core.database import SessionFactory
from app.core.enums import PolicySearchMethod
from app.models.tables import PolicyPassageRow
from app.schemas.policy_passage import PolicyPassageSchema
from app.services.policy.keyword_match import as_whole_word, build_passage_search_key, to_query_words
from app.services.policy.passages import PolicyPassage

# Serialises rebuilds across API processes; distinct from the audit log's key in records.py.
POLICY_PASSAGE_LOCK_KEY = 190_002


def _to_result(row: PolicyPassageRow, score: float, method: PolicySearchMethod) -> PolicyPassageSchema:
    return PolicyPassageSchema(
        document=row.document, heading=row.heading, content=row.content, score=score, method=method
    )


def _keyword_score(words: Sequence[str]) -> ColumnElement[float]:
    """The share of query words found as whole words, as in keyword_match.score_keyword_match."""
    hits = (PolicyPassageRow.search_key.contains(as_whole_word(word), autoescape=True) for word in words)
    matched = sum((case((hit, 1.0), else_=0.0) for hit in hits), start=literal(0.0))
    return cast(matched, Float) / len(words)


class SqlPolicyPassageIndex:
    def __init__(self, sessions: SessionFactory) -> None:
        self._sessions = sessions

    async def get_fingerprint(self) -> str | None:
        async with self._sessions() as session:
            return await session.scalar(select(PolicyPassageRow.fingerprint).limit(1))

    async def replace(
        self, fingerprint: str, passages: Sequence[PolicyPassage], embeddings: Sequence[Sequence[float]] | None
    ) -> None:
        vectors = list(embeddings) if embeddings is not None else [None] * len(passages)
        rows = [
            PolicyPassageRow(
                fingerprint=fingerprint,
                document=passage.document,
                heading=passage.heading,
                content=passage.content,
                search_key=build_passage_search_key(passage),
                embedding=list(vector) if vector is not None else None,
            )
            for passage, vector in zip(passages, vectors, strict=True)
        ]
        async with self._sessions.begin() as session:
            await session.execute(select(func.pg_advisory_xact_lock(POLICY_PASSAGE_LOCK_KEY)))
            await session.execute(delete(PolicyPassageRow))
            session.add_all(rows)

    async def search_by_embedding(self, embedding: Sequence[float], limit: int) -> list[PolicyPassageSchema]:
        distance = PolicyPassageRow.embedding.cosine_distance(list(embedding))
        statement = (
            select(PolicyPassageRow, distance)
            .where(PolicyPassageRow.embedding.is_not(None))
            .order_by(distance, PolicyPassageRow.id)
            .limit(limit)
        )
        async with self._sessions() as session:
            result = await session.execute(statement)
            return [_to_result(row, 1 - float(gap), PolicySearchMethod.EMBEDDING) for row, gap in result.all()]

    async def search_by_keyword(self, query: str, limit: int) -> list[PolicyPassageSchema]:
        words = to_query_words(query)
        if not words:
            return []
        score = _keyword_score(words).label("score")
        statement = (
            select(PolicyPassageRow, score).where(score > 0).order_by(score.desc(), PolicyPassageRow.id).limit(limit)
        )
        async with self._sessions() as session:
            result = await session.execute(statement)
            return [_to_result(row, float(value), PolicySearchMethod.KEYWORD) for row, value in result.all()]
