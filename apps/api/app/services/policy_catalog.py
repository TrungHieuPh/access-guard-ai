"""Loads policies/access-rules.yaml: version 1 of the rules, and the seed of the demo data.

Everything that applies rules asks the policy repository for the version in force instead.
"""

from functools import lru_cache

import yaml

from app.schemas.policy import AccessPolicy
from app.services.ai.policy_loader import read_policy_text

ACCESS_RULES_FILE = "access-rules.yaml"


def parse_access_policy(yaml_text: str) -> AccessPolicy:
    """Raises yaml.YAMLError or pydantic.ValidationError: invalid rules must never be used."""
    return AccessPolicy.model_validate(yaml.safe_load(yaml_text))


@lru_cache
def get_seed_policy() -> AccessPolicy:
    return parse_access_policy(read_policy_text(ACCESS_RULES_FILE))
