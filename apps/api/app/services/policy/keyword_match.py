"""Word matching for the policy search when there are no embeddings. Shared by every storage backend alike.

A passage scores the share of distinct query words it contains as whole words, accents and case ignored:
"chạy lương" finds "Chạy lương và duyệt bảng lương" but not "chạy" inside "chạyx".
"""

from collections.abc import Sequence

from app.services.policy.passages import PolicyPassage
from app.services.repositories.paging import build_search_key, to_search_words

# A whole question would otherwise turn into a long OR of mostly filler words.
MAX_QUERY_WORDS = 16
WORD_BOUNDARY = " "


def build_passage_search_key(passage: PolicyPassage) -> str:
    """Padded with spaces so a whole word is always found as " word "."""
    return f"{WORD_BOUNDARY}{build_search_key(passage.heading, passage.content)}{WORD_BOUNDARY}"


def to_query_words(query: str) -> list[str]:
    return list(dict.fromkeys(to_search_words(query)))[:MAX_QUERY_WORDS]


def as_whole_word(word: str) -> str:
    return f"{WORD_BOUNDARY}{word}{WORD_BOUNDARY}"


def score_keyword_match(search_key: str, words: Sequence[str]) -> float:
    if not words:
        return 0.0
    return sum(as_whole_word(word) in search_key for word in words) / len(words)
