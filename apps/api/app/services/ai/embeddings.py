"""Turns text into vectors for the policy search (Strategy + DIP: the search depends on Embedder only).

OpenAI today. A local model would be one more class with the same two methods; nothing else changes, because the
policy index is rebuilt whenever `model_name` differs from the one its vectors were made with.
"""

from collections.abc import Sequence
from typing import Protocol

from langchain_openai import OpenAIEmbeddings

from app.core.config import Settings

EMBEDDING_TIMEOUT_SECONDS = 10
EMBEDDING_MAX_RETRIES = 1


class Embedder(Protocol):
    @property
    def model_name(self) -> str: ...

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class OpenAIEmbedder:
    def __init__(self, embeddings: OpenAIEmbeddings, model_name: str) -> None:
        self._embeddings = embeddings
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return await self._embeddings.aembed_documents(list(texts))

    async def embed_query(self, text: str) -> list[float]:
        return await self._embeddings.aembed_query(text)


def build_embedder(settings: Settings) -> Embedder | None:
    """None without an API key: the policy search then matches words instead of meaning."""
    if not settings.openai_api_key:
        return None
    embeddings = OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
        timeout=EMBEDDING_TIMEOUT_SECONDS,
        max_retries=EMBEDDING_MAX_RETRIES,
    )
    return OpenAIEmbedder(embeddings, settings.embedding_model)
