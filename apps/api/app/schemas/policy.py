"""Structured access rules: role baselines, high-risk entitlements, SoD rules.

Strict on purpose: a typo in the YAML, the stored versions or the edit form must be refused, not silently
weaken a rule. A disabled item stays in the version for traceability; `is_enabled` decides whether it applies.
"""

from collections.abc import Iterable
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.enums import Severity, SystemType
from app.schemas.account import AccountPermissionSchema
from app.schemas.job_role import JobRoleSchema

MAX_RULE_TEXT_LENGTH = 500
SOD_RULE_ID_PATTERN = r"^SOD-\d{3,}$"

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_RULE_TEXT_LENGTH)]
SodRuleId = Annotated[str, StringConstraints(strip_whitespace=True, pattern=SOD_RULE_ID_PATTERN)]


class _StrictModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PermissionMatcher(_StrictModel):
    """One side of a SoD rule: a system, the resources it covers and (optionally) one exact permission."""

    system: SystemType
    resources: tuple[NonEmptyText, ...] = Field(min_length=1)
    permission: NonEmptyText | None = None
    excluded_permissions: tuple[NonEmptyText, ...] = ()

    def matches(self, candidate: AccountPermissionSchema) -> bool:
        if candidate.system != self.system or candidate.resource not in self.resources:
            return False
        if candidate.permission in self.excluded_permissions:
            return False
        return self.permission is None or candidate.permission == self.permission


class SodRule(_StrictModel):
    rule_id: SodRuleId
    severity: Severity
    title: NonEmptyText
    first: PermissionMatcher
    second: PermissionMatcher
    risk: NonEmptyText
    remediation: NonEmptyText
    is_enabled: bool = True

    @model_validator(mode="after")
    def _must_have_two_different_sides(self) -> Self:
        if self.first == self.second:
            raise ValueError(f"{self.rule_id}: both sides are the same permission, the rule could never apply")
        return self


class HighRiskEntitlement(_StrictModel):
    system: SystemType
    resource: NonEmptyText | None = None
    permission: NonEmptyText | None = None
    is_enabled: bool = True

    @model_validator(mode="after")
    def _must_narrow_the_system(self) -> Self:
        if self.resource is None and self.permission is None:
            raise ValueError("high-risk entitlement needs a resource or a permission")
        return self

    def matches(self, candidate: AccountPermissionSchema) -> bool:
        is_same_resource = self.resource is None or candidate.resource == self.resource
        is_same_permission = self.permission is None or candidate.permission == self.permission
        return candidate.system == self.system and is_same_resource and is_same_permission


class RoleBaseline(_StrictModel):
    department: NonEmptyText
    title: NonEmptyText
    aliases: tuple[NonEmptyText, ...] = ()
    permissions: tuple[AccountPermissionSchema, ...] = Field(min_length=1)
    is_enabled: bool = True
    """A disabled role cannot be requested any more; people already in it keep being checked against it."""

    @model_validator(mode="after")
    def _must_list_each_permission_once(self) -> Self:
        _require_unique("permission", self.permissions)
        if any(not (item.resource.strip() and item.permission.strip()) for item in self.permissions):
            raise ValueError("every permission needs a resource and a name")
        return self

    @property
    def job_role(self) -> JobRoleSchema:
        return JobRoleSchema(department=self.department, title=self.title)


def _require_unique(label: str, values: Iterable[object]) -> None:
    seen: set[object] = set()
    for value in values:
        if value in seen:
            raise ValueError(f"duplicate {label}: {value}")
        seen.add(value)


class AccessPolicy(_StrictModel):
    version: NonEmptyText
    role_baselines: tuple[RoleBaseline, ...] = Field(min_length=1)
    high_risk_entitlements: tuple[HighRiskEntitlement, ...] = Field(min_length=1)
    sod_rules: tuple[SodRule, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _must_not_repeat_rules_or_roles(self) -> Self:
        _require_unique("SoD rule", (rule.rule_id for rule in self.sod_rules))
        _require_unique("role baseline", (baseline.job_role for baseline in self.role_baselines))
        _require_unique(
            "high-risk entitlement",
            ((item.system, item.resource, item.permission) for item in self.high_risk_entitlements),
        )
        return self

    def permissions_by_role(self) -> dict[JobRoleSchema, frozenset[AccountPermissionSchema]]:
        return {baseline.job_role: frozenset(baseline.permissions) for baseline in self.role_baselines}
