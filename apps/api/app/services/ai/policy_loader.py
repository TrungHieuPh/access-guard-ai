"""Policy documents for the AI layer.

Today the two short policies are passed whole into the prompt (read_policy_text).
load_policies (chunk + embed into pgvector for RAG) is the next step once Postgres is in place.
"""

from functools import lru_cache
from pathlib import Path

POLICIES_DIR = Path(__file__).resolve().parents[3] / "policies"


@lru_cache
def read_policy_text(file_name: str) -> str:
    return (POLICIES_DIR / file_name).read_text(encoding="utf-8")


async def load_policies() -> int:
    raise NotImplementedError
