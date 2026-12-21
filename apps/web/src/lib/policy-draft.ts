// Pure edits of a rule set. The API re-checks everything; these only build the next draft to send.
import type { AccessPolicy, Entitlement, HighRiskEntitlement, JobRole, PermissionMatcher, RoleBaseline, SodRule } from "@/lib/types";

export interface PolicyItems {
  sod_rules: SodRule;
  role_baselines: RoleBaseline;
  high_risk_entitlements: HighRiskEntitlement;
}

export type PolicyList = keyof PolicyItems;
type PolicyLists = { [List in PolicyList]: PolicyItems[List][] };

/** How an item of the shown version differs from the rules in force. */
export type ItemState = "NEW" | "EDITED" | "IN_FORCE";

const SOD_RULE_PREFIX = "SOD-";
const SOD_RULE_DIGITS = 3;
const LIST_SEPARATOR = ",";

export const roleKey = ({ department, title }: JobRole) => JSON.stringify([department, title]);

const ITEM_KEY: { [List in PolicyList]: (item: PolicyItems[List]) => string } = {
  sod_rules: (rule) => rule.rule_id,
  role_baselines: roleKey,
  high_risk_entitlements: ({ system, resource, permission }) => JSON.stringify([system, resource, permission]),
};

const listOf = <List extends PolicyList>(policy: PolicyLists, list: List): PolicyLists[List] => policy[list];

export const itemKey = <List extends PolicyList>(list: List, item: PolicyItems[List]): string => ITEM_KEY[list](item);

export function findItem<List extends PolicyList>(policy: AccessPolicy, list: List, key: string) {
  return listOf(policy, list).find((item) => itemKey(list, item) === key);
}

/** Replaces the item with the same identity, or adds it at the end. */
export function withItem<List extends PolicyList>(policy: AccessPolicy, list: List, item: PolicyItems[List]): AccessPolicy {
  const key = itemKey(list, item);
  const items = listOf(policy, list);
  const nextItems = findItem(policy, list, key)
    ? items.map((existing) => (itemKey(list, existing) === key ? item : existing))
    : [...items, item];
  return { ...policy, [list]: nextItems };
}

export function withoutItem<List extends PolicyList>(policy: AccessPolicy, list: List, item: PolicyItems[List]): AccessPolicy {
  const key = itemKey(list, item);
  return { ...policy, [list]: listOf(policy, list).filter((existing) => itemKey(list, existing) !== key) };
}

export function itemState<List extends PolicyList>(active: AccessPolicy, list: List, item: PolicyItems[List]): ItemState {
  const inForce = findItem(active, list, itemKey(list, item));
  if (!inForce) return "NEW";
  return JSON.stringify(inForce) === JSON.stringify(item) ? "IN_FORCE" : "EDITED";
}

/** SOD-006 after SOD-005. Ids are never reused, because disabled rules stay in the list. */
export function nextSodRuleId(rules: SodRule[]): string {
  const highest = Math.max(0, ...rules.map((rule) => Number(rule.rule_id.slice(SOD_RULE_PREFIX.length))));
  return `${SOD_RULE_PREFIX}${String(highest + 1).padStart(SOD_RULE_DIGITS, "0")}`;
}

export const splitList = (text: string): string[] => [
  ...new Set(text.split(LIST_SEPARATOR).map((part) => part.trim()).filter(Boolean)),
];

export const joinList = (values: string[]): string => values.join(`${LIST_SEPARATOR} `);

function matches({ system, resources, permission, excluded_permissions }: PermissionMatcher, candidate: Entitlement): boolean {
  if (candidate.system !== system || !resources.includes(candidate.resource)) return false;
  if (excluded_permissions.includes(candidate.permission)) return false;
  return permission === null || candidate.permission === permission;
}

/** False often means a typo: a rule on a misspelled resource never applies to anyone. */
export const isUsedByAnyRole = (policy: AccessPolicy, matcher: PermissionMatcher): boolean =>
  policy.role_baselines.some((baseline) => baseline.permissions.some((permission) => matches(matcher, permission)));
