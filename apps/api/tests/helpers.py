"""Shared by the tests: the rules of policies/access-rules.yaml, without a policy repository."""

from app.schemas.account import AccountPermissionSchema
from app.schemas.policy import AccessPolicy
from app.services.policy_catalog import get_seed_policy
from app.services.rule_engine.sod import SodViolation, evaluate_sod_conflicts


class SeedPolicySource:
    def get_active_policy(self) -> AccessPolicy:
        return get_seed_policy()


def find_seed_conflicts(permissions: frozenset[AccountPermissionSchema]) -> list[SodViolation]:
    return evaluate_sod_conflicts(permissions, get_seed_policy().sod_rules)
