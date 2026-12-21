"use client";

import { Pencil, Plus, Power, PowerOff, Trash2, type LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ComponentProps, ReactNode } from "react";

import { SeverityBadge } from "@/components/status-badge";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { entitlementLabel, formatJobRole } from "@/lib/labels";
import { itemKey, itemState, withItem, withoutItem, type PolicyItems, type PolicyList } from "@/lib/policy-draft";
import type { AccessPolicy, RoleBaseline, SodRule } from "@/lib/types";
import { cn } from "@/lib/utils";

import { useDescribeHighRisk, useDescribeMatcher } from "./use-describe-matcher";

export type PolicyDialog =
  | { list: "sod_rules"; item: SodRule | null }
  | { list: "role_baselines"; item: RoleBaseline | null }
  | { list: "high_risk_entitlements"; item: null };

export interface PolicyEditing {
  isBusy: boolean;
  onOpenDialog: (dialog: PolicyDialog) => void;
  onChange: (policy: AccessPolicy) => void;
}

interface PolicyRulesProps {
  policy: AccessPolicy;
  /** The rules in force, to mark what the shown version changes. */
  active: AccessPolicy;
  /** Absent when the person or the version is read-only. */
  editing?: PolicyEditing;
}

function PolicySection({
  title,
  description,
  addLabel,
  isBusy,
  onAdd,
  children,
}: {
  title: string;
  description: string;
  addLabel: string;
  isBusy?: boolean;
  onAdd?: () => void;
  children: ReactNode;
}) {
  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex max-w-2xl flex-col gap-1">
          <h2 className="font-heading text-base font-semibold">{title}</h2>
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>
        {onAdd && (
          <Button variant="outline" size="sm" disabled={isBusy} onClick={onAdd}>
            <Plus data-icon="inline-start" />
            {addLabel}
          </Button>
        )}
      </div>
      {children}
    </section>
  );
}

interface ItemProps<List extends PolicyList> extends PolicyRulesProps {
  list: List;
  item: PolicyItems[List];
  label: string;
}

function ItemFlags<List extends PolicyList>({ active, list, item }: Pick<ItemProps<List>, "active" | "list" | "item">) {
  const t = useTranslations("accessPolicy");
  const state = itemState(active, list, item);
  return (
    <>
      {!item.is_enabled && <Badge variant="outline">{t("disabled")}</Badge>}
      {state !== "IN_FORCE" && <Badge variant="info">{t(`itemState.${state}`)}</Badge>}
    </>
  );
}

function ItemButton({ icon: Icon, text, label, ...props }: ComponentProps<typeof Button> & { icon: LucideIcon; text: string; label: string }) {
  return (
    <Button variant="outline" size="sm" aria-label={`${text}: ${label}`} {...props}>
      <Icon data-icon="inline-start" />
      {text}
    </Button>
  );
}

/** Rules in force are only switched off; removing is for items this draft added. */
function ItemActions<List extends PolicyList>({
  policy,
  active,
  editing,
  list,
  item,
  label,
  onEdit,
}: ItemProps<List> & { onEdit?: () => void }) {
  const t = useTranslations("accessPolicy");
  if (!editing) return null;
  const { isBusy, onChange } = editing;
  const isNew = itemState(active, list, item) === "NEW";
  const toggled = { ...item, is_enabled: !item.is_enabled };
  return (
    <div className="flex flex-wrap gap-2">
      {onEdit && <ItemButton icon={Pencil} text={t("edit")} label={label} disabled={isBusy} onClick={onEdit} />}
      {isNew ? (
        <ItemButton
          icon={Trash2}
          text={t("remove")}
          label={label}
          disabled={isBusy}
          onClick={() => onChange(withoutItem(policy, list, item))}
        />
      ) : (
        <ItemButton
          icon={item.is_enabled ? PowerOff : Power}
          text={item.is_enabled ? t("disable") : t("enable")}
          label={label}
          disabled={isBusy}
          onClick={() => onChange(withItem(policy, list, toggled))}
        />
      )}
    </div>
  );
}

const dimmedWhenOff = (isEnabled: boolean) => cn(!isEnabled && "text-muted-foreground");

function SodRules({ policy, active, editing }: PolicyRulesProps) {
  const t = useTranslations("accessPolicy");
  const describeMatcher = useDescribeMatcher();
  return (
    <Accordion type="multiple">
      {policy.sod_rules.map((rule) => (
        <AccordionItem key={rule.rule_id} value={rule.rule_id}>
          <AccordionTrigger>
            <span className={cn("flex flex-1 flex-wrap items-center gap-2", dimmedWhenOff(rule.is_enabled))}>
              <span className="font-mono text-xs">{rule.rule_id}</span>
              <SeverityBadge severity={rule.severity} />
              {rule.title}
              <ItemFlags active={active} list="sod_rules" item={rule} />
            </span>
          </AccordionTrigger>
          <AccordionContent className="flex flex-col gap-4">
            <p className="flex flex-wrap items-center gap-2 text-foreground">
              <Badge variant="outline" className="h-auto whitespace-normal">{describeMatcher(rule.first)}</Badge>
              {t("conflictsWith")}
              <Badge variant="outline" className="h-auto whitespace-normal">{describeMatcher(rule.second)}</Badge>
            </p>
            <dl className="grid gap-3 sm:grid-cols-2">
              <div>
                <dt className="text-xs">{t("risk")}</dt>
                <dd className="text-foreground">{rule.risk}</dd>
              </div>
              <div>
                <dt className="text-xs">{t("remediation")}</dt>
                <dd className="text-foreground">{rule.remediation}</dd>
              </div>
            </dl>
            <ItemActions
              policy={policy}
              active={active}
              editing={editing}
              list="sod_rules"
              item={rule}
              label={rule.rule_id}
              onEdit={() => editing?.onOpenDialog({ list: "sod_rules", item: rule })}
            />
          </AccordionContent>
        </AccordionItem>
      ))}
    </Accordion>
  );
}

function RoleBaselines({ policy, active, editing }: PolicyRulesProps) {
  const t = useTranslations("accessPolicy");
  return (
    <Accordion type="multiple">
      {policy.role_baselines.map((baseline) => {
        const role = formatJobRole(baseline);
        return (
          <AccordionItem key={role} value={role}>
            <AccordionTrigger>
              <span className="flex flex-1 flex-wrap items-center justify-between gap-2">
                <span className={cn("flex flex-wrap items-center gap-2", dimmedWhenOff(baseline.is_enabled))}>
                  {role}
                  <ItemFlags active={active} list="role_baselines" item={baseline} />
                </span>
                <span className="text-xs font-normal text-muted-foreground tabular-nums">
                  {t("permissionCount", { count: baseline.permissions.length })}
                </span>
              </span>
            </AccordionTrigger>
            <AccordionContent className="flex flex-col gap-4">
              <ul className="flex flex-col gap-1">
                {baseline.permissions.map((permission) => (
                  <li key={entitlementLabel(permission)}>{entitlementLabel(permission)}</li>
                ))}
              </ul>
              {baseline.aliases.length > 0 && <p>{t("aliasList", { aliases: baseline.aliases.join(", ") })}</p>}
              <ItemActions
                policy={policy}
                active={active}
                editing={editing}
                list="role_baselines"
                item={baseline}
                label={role}
                onEdit={() => editing?.onOpenDialog({ list: "role_baselines", item: baseline })}
              />
            </AccordionContent>
          </AccordionItem>
        );
      })}
    </Accordion>
  );
}

function HighRiskList({ policy, active, editing }: PolicyRulesProps) {
  const describeHighRisk = useDescribeHighRisk();
  return (
    <ul className="flex flex-col">
      {policy.high_risk_entitlements.map((entitlement) => {
        const label = describeHighRisk(entitlement);
        return (
          <li
            key={itemKey("high_risk_entitlements", entitlement)}
            className="flex min-h-12 flex-wrap items-center justify-between gap-2 border-b py-2 text-sm last:border-b-0"
          >
            <span className={cn("flex flex-wrap items-center gap-2", dimmedWhenOff(entitlement.is_enabled))}>
              {label}
              <ItemFlags active={active} list="high_risk_entitlements" item={entitlement} />
            </span>
            <ItemActions
              policy={policy}
              active={active}
              editing={editing}
              list="high_risk_entitlements"
              item={entitlement}
              label={label}
            />
          </li>
        );
      })}
    </ul>
  );
}

/** One version of the rules: SoD pairs, standard access by role and sensitive access. */
export function PolicyRules(props: PolicyRulesProps) {
  const t = useTranslations("accessPolicy");
  const { editing } = props;
  const openEmptyDialog = (dialog: PolicyDialog) => (editing ? () => editing.onOpenDialog(dialog) : undefined);
  return (
    <div className="flex flex-col gap-10">
      <PolicySection
        title={t("sodTitle")}
        description={t("sodDescription")}
        addLabel={t("addSodRule")}
        isBusy={editing?.isBusy}
        onAdd={openEmptyDialog({ list: "sod_rules", item: null })}
      >
        <SodRules {...props} />
      </PolicySection>
      <PolicySection
        title={t("baselinesTitle")}
        description={t("baselinesDescription")}
        addLabel={t("addRole")}
        isBusy={editing?.isBusy}
        onAdd={openEmptyDialog({ list: "role_baselines", item: null })}
      >
        <RoleBaselines {...props} />
      </PolicySection>
      <PolicySection
        title={t("highRiskTitle")}
        description={t("highRiskDescription")}
        addLabel={t("addHighRisk")}
        isBusy={editing?.isBusy}
        onAdd={openEmptyDialog({ list: "high_risk_entitlements", item: null })}
      >
        <HighRiskList {...props} />
      </PolicySection>
    </div>
  );
}
