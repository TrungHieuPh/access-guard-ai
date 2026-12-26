"""Finds the policy passages relevant to a question: by meaning when embeddings work, by words otherwise.

The index follows the rules in force without any event: each search compares the index fingerprint with the one the
active policy and the embedding model give now, and rebuilds the index when they differ (a new version was approved,
or the model changed). Read-only for its callers: it never decides anything, it only finds text to cite.
"""

import asyncio
import logging
import time
from collections.abc import Sequence
from typing import Protocol

from openai import OpenAIError

from app.schemas.policy_passage import PolicyPassageSchema
from app.services.ai.embeddings import Embedder
from app.services.policy.passages import PolicyPassage, build_policy_passages, fingerprint_passages
from app.services.repositories import ActivePolicySource, PolicyPassageIndex

logger = logging.getLogger(__name__)

DEFAULT_PASSAGE_LIMIT = 4
MAX_PASSAGE_LIMIT = 10
MAX_QUERY_LENGTH = 500
# After a failed embedding call the index keeps words only; try the model again after this long, not on every search.
EMBEDDING_RETRY_SECONDS = 300.0

EMBEDDING_ERRORS = (OpenAIError, TimeoutError)


class PolicySearch(Protocol):
    async def search(self, query: str, limit: int = DEFAULT_PASSAGE_LIMIT) -> list[PolicyPassageSchema]: ...


class PolicySearchService:
    def __init__(self, policy_source: ActivePolicySource, index: PolicyPassageIndex, embedder: Embedder | None) -> None:
        self._policy_source = policy_source
        self._index = index
        self._embedder = embedder
        self._lock = asyncio.Lock()
        self._embedding_failed_at: float | None = None

    async def search(self, query: str, limit: int = DEFAULT_PASSAGE_LIMIT) -> list[PolicyPassageSchema]:
        query = query.strip()[:MAX_QUERY_LENGTH]
        limit = max(1, min(limit, MAX_PASSAGE_LIMIT))
        if not query:
            return []
        has_embeddings = await self._ensure_index()
        if has_embeddings and self._embedder is not None:
            passages = await self._search_by_meaning(self._embedder, query, limit)
            if passages is not None:
                return passages
        return await self._index.search_by_keyword(query, limit)

    async def _ensure_index(self) -> bool:
        """Rebuilds the index if stale; True when it holds embeddings of the current model."""
        passages = build_policy_passages(self._policy_source.get_active_policy())
        with_model = fingerprint_passages(passages, self._embedder.model_name) if self._embedder else None
        words_only = fingerprint_passages(passages, None)
        async with self._lock:
            current = await self._index.get_fingerprint()
            if with_model is not None and current == with_model:
                return True
            if current == words_only and not self._should_retry_embedding():
                return False
            return await self._rebuild(passages, with_model, words_only)

    async def _rebuild(self, passages: Sequence[PolicyPassage], with_model: str | None, words_only: str) -> bool:
        if self._embedder is None or with_model is None:
            await self._index.replace(words_only, passages, None)
            return False
        try:
            vectors = await self._embedder.embed_documents([passage.text_to_embed for passage in passages])
        except EMBEDDING_ERRORS as error:
            logger.warning("policy_index_embedding_failed", extra={"error": type(error).__name__})
            self._embedding_failed_at = time.monotonic()
            await self._index.replace(words_only, passages, None)
            return False
        self._embedding_failed_at = None
        await self._index.replace(with_model, passages, vectors)
        logger.info("policy_index_rebuilt", extra={"passages": len(passages), "model": self._embedder.model_name})
        return True

    def _should_retry_embedding(self) -> bool:
        if self._embedder is None:
            return False
        if self._embedding_failed_at is None:
            return True
        return time.monotonic() - self._embedding_failed_at >= EMBEDDING_RETRY_SECONDS

    async def _search_by_meaning(self, embedder: Embedder, query: str, limit: int) -> list[PolicyPassageSchema] | None:
        """None when the query cannot be embedded right now: the caller falls back to words."""
        try:
            vector = await embedder.embed_query(query)
        except EMBEDDING_ERRORS as error:
            logger.warning("policy_query_embedding_failed", extra={"error": type(error).__name__})
            return None
        return await self._index.search_by_embedding(vector, limit)
