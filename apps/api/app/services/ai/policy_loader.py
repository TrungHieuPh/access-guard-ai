"""Policy documents for the AI layer, as written in apps/api/policies.

The search over them (passages + pgvector) lives in services/policy/search.py.
"""

from functools import lru_cache
from pathlib import Path

POLICIES_DIR = Path(__file__).resolve().parents[3] / "policies"


@lru_cache
def read_policy_text(file_name: str) -> str:
    return (POLICIES_DIR / file_name).read_text(encoding="utf-8")
