"""Shared by the tests: the rules of policies/access-rules.yaml, without a policy repository."""

from app.schemas.account import AccountPermissionSchema
from app.schemas.agent import AgentRunItemSchema, AgentRunSchema
from app.schemas.page import MAX_PAGE_LIMIT, PageQuery
from app.schemas.policy import AccessPolicy
from app.services.policy_catalog import get_seed_policy
from app.services.rule_engine.sod import SodViolation, evaluate_sod_conflicts

EVERYTHING = PageQuery(limit=MAX_PAGE_LIMIT)
"""One page that holds all the rows a test creates."""


def get_only_item(run: AgentRunSchema) -> AgentRunItemSchema:
    [item] = run.items
    return item


class SeedPolicySource:
    def get_active_policy(self) -> AccessPolicy:
        return get_seed_policy()


def find_seed_conflicts(permissions: frozenset[AccountPermissionSchema]) -> list[SodViolation]:
    return evaluate_sod_conflicts(permissions, get_seed_policy().sod_rules)
