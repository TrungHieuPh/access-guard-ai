"""Compares two versions of the access rules. Pure: no I/O, no AI.

A rule is identified by its code, a role by department + title, and a high-risk entitlement by its own content.
"""

import json
from collections.abc import Callable, Mapping

from app.core.enums import PolicyChangeKind, PolicySection
from app.schemas.account import AccountPermissionSchema
from app.schemas.policy import AccessPolicy, HighRiskEntitlement, PermissionMatcher, RoleBaseline, SodRule
from app.schemas.policy_version import FieldChangeSchema, PolicyChangeSchema
from app.services.labels import ANY_PERMISSION_LABEL, ANY_RESOURCE_LABEL, SYSTEM_LABELS

type PolicyItem = SodRule | RoleBaseline | HighRiskEntitlement
type ItemKey = tuple[PolicySection, str]


def describe_matcher(matcher: PermissionMatcher) -> str:
    resources = ", ".join(matcher.resources) or ANY_RESOURCE_LABEL
    text = f"{SYSTEM_LABELS[matcher.system]} / {resources}: {matcher.permission or ANY_PERMISSION_LABEL}"
    if matcher.excluded_permissions:
        text += f" (trừ {', '.join(matcher.excluded_permissions)})"
    return text


def describe_entitlement(entitlement: HighRiskEntitlement) -> str:
    resource = entitlement.resource or ANY_RESOURCE_LABEL
    return f"{SYSTEM_LABELS[entitlement.system]} / {resource}: {entitlement.permission or ANY_PERMISSION_LABEL}"


def _describe_permission(permission: AccountPermissionSchema) -> str:
    return f"{SYSTEM_LABELS[permission.system]} / {permission.resource}: {permission.permission}"


def _build_key(*parts: str | None) -> str:
    """Unambiguous on purpose: two items sharing a key would hide one of them from the approver."""
    return json.dumps(parts, ensure_ascii=False)


def index_items(policy: AccessPolicy) -> dict[ItemKey, PolicyItem]:
    items: dict[ItemKey, PolicyItem] = {(PolicySection.SOD_RULE, rule.rule_id): rule for rule in policy.sod_rules}
    for baseline in policy.role_baselines:
        items[(PolicySection.ROLE_BASELINE, _build_key(baseline.department, baseline.title))] = baseline
    for entitlement in policy.high_risk_entitlements:
        key = _build_key(entitlement.system, entitlement.resource, entitlement.permission)
        items[(PolicySection.HIGH_RISK, key)] = entitlement
    return items


def _label_of(item: PolicyItem) -> str:
    if isinstance(item, SodRule):
        return f"{item.rule_id} {item.title}"
    if isinstance(item, RoleBaseline):
        return f"{item.department} / {item.title}"
    return describe_entitlement(item)


def _text_change(field: str, before: str, after: str) -> list[FieldChangeSchema]:
    return [FieldChangeSchema(field=field, before=before, after=after)] if before != after else []


def _list_change(field: str, before: list[str], after: list[str]) -> list[FieldChangeSchema]:
    removed = ", ".join(item for item in before if item not in after)
    added = ", ".join(item for item in after if item not in before)
    return [FieldChangeSchema(field=field, before=removed or None, after=added or None)] if removed or added else []


def _compare_sod_rules(before: SodRule, after: SodRule) -> list[FieldChangeSchema]:
    readers: Mapping[str, Callable[[SodRule], str]] = {
        "severity": lambda rule: rule.severity.value,
        "title": lambda rule: rule.title,
        "first": lambda rule: describe_matcher(rule.first),
        "second": lambda rule: describe_matcher(rule.second),
        "risk": lambda rule: rule.risk,
        "remediation": lambda rule: rule.remediation,
    }
    return [change for field, read in readers.items() for change in _text_change(field, read(before), read(after))]


def _compare_baselines(before: RoleBaseline, after: RoleBaseline) -> list[FieldChangeSchema]:
    permissions = [[_describe_permission(p) for p in baseline.permissions] for baseline in (before, after)]
    return [
        *_list_change("permissions", *permissions),
        *_list_change("aliases", list(before.aliases), list(after.aliases)),
    ]


def _compare_fields(before: PolicyItem, after: PolicyItem) -> tuple[FieldChangeSchema, ...]:
    if isinstance(before, SodRule) and isinstance(after, SodRule):
        return tuple(_compare_sod_rules(before, after))
    if isinstance(before, RoleBaseline) and isinstance(after, RoleBaseline):
        return tuple(_compare_baselines(before, after))
    return ()


def _describe_new_item(item: PolicyItem) -> tuple[FieldChangeSchema, ...]:
    """The approver must be able to read a new rule in full, not only its name."""
    if isinstance(item, SodRule):
        texts = {
            "severity": item.severity.value,
            "first": describe_matcher(item.first),
            "second": describe_matcher(item.second),
            "risk": item.risk,
            "remediation": item.remediation,
        }
        return tuple(FieldChangeSchema(field=field, after=text) for field, text in texts.items())
    if isinstance(item, RoleBaseline):
        return tuple(_list_change("permissions", [], [_describe_permission(p) for p in item.permissions]))
    return ()


def _compare_item(key: ItemKey, before: PolicyItem | None, after: PolicyItem | None) -> PolicyChangeSchema | None:
    if before == after:
        return None
    if before is None or after is None:
        kind = PolicyChangeKind.ADDED if after is not None else PolicyChangeKind.REMOVED
        fields = _describe_new_item(after) if after is not None else ()
    else:
        fields = _compare_fields(before, after)
        kind = PolicyChangeKind.UPDATED
        if before.is_enabled != after.is_enabled:
            kind = PolicyChangeKind.ENABLED if after.is_enabled else PolicyChangeKind.DISABLED
    # `before` and `after` cannot both be None: the key comes from one of the two versions.
    item = after if after is not None else before
    assert item is not None
    # Reordering a list changes nothing the engine sees, so it is not a change worth approving.
    if kind is PolicyChangeKind.UPDATED and not fields:
        return None
    return PolicyChangeSchema(section=key[0], kind=kind, key=key[1], label=_label_of(item), fields=fields)


def compare_policies(before: AccessPolicy, after: AccessPolicy) -> tuple[PolicyChangeSchema, ...]:
    old_items, new_items = index_items(before), index_items(after)
    keys = [*old_items, *(key for key in new_items if key not in old_items)]
    changes = (_compare_item(key, old_items.get(key), new_items.get(key)) for key in keys)
    return tuple(change for change in changes if change is not None)


def merge_restored_policy(restored: AccessPolicy, active: AccessPolicy) -> AccessPolicy:
    """The old content, plus everything added since then, switched off: going back never deletes a rule."""
    known = index_items(restored)
    added_later = [
        item.model_copy(update={"is_enabled": False}) for key, item in index_items(active).items() if key not in known
    ]
    return restored.model_copy(
        update={
            "sod_rules": (*restored.sod_rules, *(i for i in added_later if isinstance(i, SodRule))),
            "role_baselines": (*restored.role_baselines, *(i for i in added_later if isinstance(i, RoleBaseline))),
            "high_risk_entitlements": (
                *restored.high_risk_entitlements,
                *(i for i in added_later if isinstance(i, HighRiskEntitlement)),
            ),
        }
    )
