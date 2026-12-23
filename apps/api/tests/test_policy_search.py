"""The policy search behind RAG: passages, the index on both stores, the search service and its fallbacks."""

import zlib
from collections.abc import AsyncIterator, Sequence
from pathlib import Path

import pytest

from app.api.deps import ServiceContainer
from app.core.enums import AgentToolName, PolicyDocument, PolicySearchMethod, StorageBackend
from app.schemas.policy import AccessPolicy
from app.schemas.policy_passage import PolicyPassageSchema
from app.services.agent.service import build_default_configuration
from app.services.agent.toolbox import AgentToolbox
from app.services.policy.keyword_match import build_passage_search_key, score_keyword_match, to_query_words
from app.services.policy.passages import (
    HEADING_SEPARATOR,
    PolicyPassage,
    build_policy_passages,
    fingerprint_passages,
    split_into_passages,
)
from app.services.policy.search import EMBEDDING_RETRY_SECONDS, MAX_PASSAGE_LIMIT, PolicySearchService
from app.services.policy_catalog import get_seed_policy
from app.services.repositories import PolicyPassageIndex
from app.services.repositories.in_memory import InMemoryPolicyPassageIndex
from app.services.repositories.paging import to_search_words
from app.services.seed import DEMO_COMPANY
from app.services.storage import build_stores
from tests.helpers import SeedPolicySource
from tests.postgres import build_test_settings, wipe_database

FAKE_MODEL = "fake-bag-of-words"
FAKE_DIMENSIONS = 64
PAYROLL_QUERY = "chạy lương và duyệt bảng lương"
PAYROLL_RULE = "SOD-010"


class FakeEmbedder:
    """Deterministic bag of words: texts sharing words get close vectors, with no network call."""

    def __init__(self, *, is_failing: bool = False) -> None:
        self.is_failing = is_failing
        self.document_calls = 0

    @property
    def model_name(self) -> str:
        return FAKE_MODEL

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        self.document_calls += 1
        if self.is_failing:
            raise TimeoutError
        return [self._embed(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        if self.is_failing:
            raise TimeoutError
        return self._embed(text)

    @staticmethod
    def _embed(text: str) -> list[float]:
        vector = [0.0] * FAKE_DIMENSIONS
        for word in to_search_words(text):
            vector[zlib.crc32(word.encode()) % FAKE_DIMENSIONS] += 1.0
        return vector


class MutablePolicySource:
    def __init__(self, policy: AccessPolicy) -> None:
        self.policy = policy

    def get_active_policy(self) -> AccessPolicy:
        return self.policy


def _headings(results: Sequence[PolicyPassageSchema]) -> list[str]:
    return [result.heading for result in results]


# ---- passages (pure) --------------------------------------------------------------------------------------------


def test_a_document_is_cut_at_its_sections_and_subsections() -> None:
    text = "\n".join(
        [
            "# Checklist",
            "Giới thiệu.",
            "## 1. Chuẩn bị",
            "Bước một.",
            "## 3. Các bước",
            "### 3.2. GitHub",
            "Thu hồi repo.",
            "## 4. Trống",
        ]
    )

    passages = split_into_passages(PolicyDocument.OFFBOARDING_CHECKLIST, text)

    assert [(passage.heading, passage.content) for passage in passages] == [
        ("Checklist", "Giới thiệu."),
        ("1. Chuẩn bị", "Bước một."),
        (f"3. Các bước{HEADING_SEPARATOR}3.2. GitHub", "Thu hồi repo."),
    ]


def test_every_sod_rule_in_force_is_a_passage() -> None:
    policy = get_seed_policy()
    passages = build_policy_passages(policy)

    headings = [passage.heading for passage in passages if passage.document is PolicyDocument.SOD_RULES]

    assert [heading.split()[0] for heading in headings] == [rule.rule_id for rule in policy.sod_rules]


def test_the_fingerprint_changes_with_the_passages_and_the_model() -> None:
    passages = build_policy_passages(get_seed_policy())
    fewer = passages[1:]

    assert fingerprint_passages(passages, FAKE_MODEL) == fingerprint_passages(list(passages), FAKE_MODEL)
    assert fingerprint_passages(passages, FAKE_MODEL) != fingerprint_passages(passages, None)
    assert fingerprint_passages(passages, FAKE_MODEL) != fingerprint_passages(fewer, FAKE_MODEL)


def test_keyword_match_counts_whole_words_without_accents() -> None:
    search_key = build_passage_search_key(PolicyPassage(PolicyDocument.SOD_RULES, "Chạy lương", "Duyệt bảng lương."))

    assert score_keyword_match(search_key, to_query_words("chay luong")) == 1.0
    assert score_keyword_match(search_key, to_query_words("chạy kho")) == 0.5
    assert score_keyword_match(search_key, to_query_words("lươn")) == 0.0
    assert score_keyword_match(search_key, []) == 0.0


# ---- the index, on the store the suite runs on ------------------------------------------------------------------


@pytest.fixture
async def passage_index(tmp_path: Path) -> AsyncIterator[PolicyPassageIndex]:
    settings = build_test_settings(tmp_path)
    if settings.storage_backend is StorageBackend.POSTGRES:
        await wipe_database(settings)
    stores = build_stores(settings, DEMO_COMPANY, build_default_configuration(settings.llm_model))
    await stores.start()
    yield stores.policy_passages
    await stores.stop()


async def test_the_index_finds_passages_by_words_and_by_vectors(passage_index: PolicyPassageIndex) -> None:
    passages = build_policy_passages(get_seed_policy())
    embedder = FakeEmbedder()
    vectors = await embedder.embed_documents([passage.text_to_embed for passage in passages])

    await passage_index.replace("first", passages, vectors)

    assert await passage_index.get_fingerprint() == "first"
    by_words = await passage_index.search_by_keyword(PAYROLL_QUERY, 3)
    by_meaning = await passage_index.search_by_embedding(await embedder.embed_query(PAYROLL_QUERY), 3)
    assert by_words[0].heading.startswith(PAYROLL_RULE)
    assert by_words[0].method is PolicySearchMethod.KEYWORD
    assert any(heading.startswith(PAYROLL_RULE) for heading in _headings(by_meaning))
    assert by_meaning[0].method is PolicySearchMethod.EMBEDDING
    assert len(by_meaning) == 3
    assert [result.score for result in by_meaning] == sorted((result.score for result in by_meaning), reverse=True)


async def test_replacing_the_index_drops_the_old_passages_and_vectors(passage_index: PolicyPassageIndex) -> None:
    passages = build_policy_passages(get_seed_policy())
    vectors = await FakeEmbedder().embed_documents([passage.text_to_embed for passage in passages])
    await passage_index.replace("first", passages, vectors)

    await passage_index.replace("second", passages[:1], None)

    assert await passage_index.get_fingerprint() == "second"
    assert await passage_index.search_by_embedding(vectors[0], 3) == []
    assert _headings(await passage_index.search_by_keyword(PAYROLL_QUERY, 3)) == [passages[0].heading]


async def test_a_query_without_words_matches_nothing(passage_index: PolicyPassageIndex) -> None:
    await passage_index.replace("first", build_policy_passages(get_seed_policy()), None)

    assert await passage_index.search_by_keyword("  ...  ", 3) == []


# ---- the search service ---------------------------------------------------------------------------------------


async def test_the_search_embeds_the_policy_once_and_finds_by_meaning() -> None:
    embedder = FakeEmbedder()
    search = PolicySearchService(SeedPolicySource(), InMemoryPolicyPassageIndex(), embedder)

    first = await search.search(PAYROLL_QUERY)
    await search.search("tạo hóa đơn nhà cung cấp")

    assert any(heading.startswith(PAYROLL_RULE) for heading in _headings(first))
    assert {result.method for result in first} == {PolicySearchMethod.EMBEDDING}
    assert embedder.document_calls == 1


async def test_without_an_embedder_the_search_matches_words() -> None:
    search = PolicySearchService(SeedPolicySource(), InMemoryPolicyPassageIndex(), None)

    results = await search.search(PAYROLL_QUERY)

    assert results[0].heading.startswith(PAYROLL_RULE)
    assert {result.method for result in results} == {PolicySearchMethod.KEYWORD}


async def test_a_failing_embedder_falls_back_to_words_and_waits_before_retrying() -> None:
    embedder = FakeEmbedder(is_failing=True)
    search = PolicySearchService(SeedPolicySource(), InMemoryPolicyPassageIndex(), embedder)

    first = await search.search(PAYROLL_QUERY)
    await search.search(PAYROLL_QUERY)

    assert first[0].heading.startswith(PAYROLL_RULE)
    assert first[0].method is PolicySearchMethod.KEYWORD
    assert embedder.document_calls == 1


async def test_the_embedder_is_tried_again_after_the_retry_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    embedder = FakeEmbedder(is_failing=True)
    search = PolicySearchService(SeedPolicySource(), InMemoryPolicyPassageIndex(), embedder)
    await search.search(PAYROLL_QUERY)
    embedder.is_failing = False
    now = 1_000.0
    monkeypatch.setattr("app.services.policy.search.time.monotonic", lambda: now + EMBEDDING_RETRY_SECONDS)
    search._embedding_failed_at = now

    results = await search.search(PAYROLL_QUERY)

    assert results[0].method is PolicySearchMethod.EMBEDDING
    assert embedder.document_calls == 2


async def test_a_new_policy_version_rebuilds_the_index() -> None:
    source = MutablePolicySource(get_seed_policy())
    embedder = FakeEmbedder()
    search = PolicySearchService(source, InMemoryPolicyPassageIndex(), embedder)
    await search.search(PAYROLL_QUERY)

    remaining = tuple(rule for rule in source.policy.sod_rules if rule.rule_id != PAYROLL_RULE)
    source.policy = source.policy.model_copy(update={"sod_rules": remaining})
    results = await search.search(PAYROLL_QUERY, MAX_PASSAGE_LIMIT)

    assert embedder.document_calls == 2
    assert not any(heading.startswith(PAYROLL_RULE) for heading in _headings(results))


async def test_an_empty_query_and_the_limit_are_bounded() -> None:
    search = PolicySearchService(SeedPolicySource(), InMemoryPolicyPassageIndex(), FakeEmbedder())

    assert await search.search("   ") == []
    assert len(await search.search(PAYROLL_QUERY, MAX_PASSAGE_LIMIT + 50)) == MAX_PASSAGE_LIMIT
    assert len(await search.search(PAYROLL_QUERY, 0)) == 1


# ---- the agent tool ---------------------------------------------------------------------------------------------


async def test_the_agent_searches_the_policy_only_when_a_search_is_wired(container: ServiceContainer) -> None:
    search = PolicySearchService(SeedPolicySource(), InMemoryPolicyPassageIndex(), None)
    tools = list(AgentToolName)
    without_search = AgentToolbox(container.directory, SeedPolicySource(), container.facade, tools)
    with_search = AgentToolbox(container.directory, SeedPolicySource(), container.facade, tools, search)

    result = await with_search.call(AgentToolName.SEARCH_POLICY, {"query": PAYROLL_QUERY})

    assert AgentToolName.SEARCH_POLICY not in without_search.tools
    assert isinstance(result, list)
    assert result[0].heading.startswith(PAYROLL_RULE)
    assert with_search.steps[-1].tool is AgentToolName.SEARCH_POLICY
