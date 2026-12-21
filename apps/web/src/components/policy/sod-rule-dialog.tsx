"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useMemo } from "react";
import { Controller, useForm, useWatch, type UseFormReturn } from "react-hook-form";
import { z } from "zod";

import { Field, FieldDescription, FieldLabel, FieldLegend, FieldSet } from "@/components/ui/field";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { isUsedByAnyRole, joinList, nextSodRuleId, splitList, withItem } from "@/lib/policy-draft";
import { SEVERITIES, SYSTEMS, type AccessPolicy, type PermissionMatcher, type SodRule, type SystemType } from "@/lib/types";

import { MAX_RULE_TEXT_LENGTH, RuleFormDialog, SystemField, TextField, type RuleDialogProps } from "./form-parts";

type FormT = ReturnType<typeof useTranslations<"accessPolicy.form">>;
type Side = "first" | "second";

/** Lists are typed as comma-separated text. */
interface SideValues {
  system: SystemType;
  resources: string;
  permission: string;
  excluded: string;
}

function buildSchema(t: FormT) {
  const text = z.string().trim().min(1, t("requiredText")).max(MAX_RULE_TEXT_LENGTH, t("tooLong", { max: MAX_RULE_TEXT_LENGTH }));
  const side = z.object({
    system: z.enum(SYSTEMS),
    resources: z.string().refine((value) => splitList(value).length > 0, t("requiredText")),
    permission: z.string().trim(),
    excluded: z.string(),
  });
  return z
    .object({ severity: z.enum(SEVERITIES), title: text, first: side, second: side, risk: text, remediation: text })
    .refine(({ first, second }) => JSON.stringify(toMatcher(first)) !== JSON.stringify(toMatcher(second)), {
      message: t("sameSides"),
      path: ["second", "resources"],
    });
}

type FormValues = z.infer<ReturnType<typeof buildSchema>>;

const EMPTY_SIDE: SideValues = { system: "ERP", resources: "", permission: "", excluded: "" };

function toMatcher({ system, resources, permission, excluded }: SideValues): PermissionMatcher {
  const exactPermission = permission.trim() || null;
  return {
    system,
    resources: splitList(resources),
    permission: exactPermission,
    // Exclusions only narrow "any permission".
    excluded_permissions: exactPermission ? [] : splitList(excluded),
  };
}

const toSideValues = ({ system, resources, permission, excluded_permissions }: PermissionMatcher): SideValues => ({
  system,
  resources: joinList(resources),
  permission: permission ?? "",
  excluded: joinList(excluded_permissions),
});

function toFormValues(rule: SodRule | null): FormValues {
  if (!rule) return { severity: "HIGH", title: "", first: EMPTY_SIDE, second: EMPTY_SIDE, risk: "", remediation: "" };
  const { severity, title, first, second, risk, remediation } = rule;
  return { severity, title, first: toSideValues(first), second: toSideValues(second), risk, remediation };
}

function SeverityField({ control }: Pick<UseFormReturn<FormValues>, "control">) {
  const t = useTranslations("accessPolicy.form");
  return (
    <Controller
      control={control}
      name="severity"
      render={({ field }) => (
        <Field>
          <FieldLabel htmlFor="severity">{t("severity")}</FieldLabel>
          <Select value={field.value} onValueChange={field.onChange}>
            <SelectTrigger id="severity" className="w-full sm:w-48">
              <SelectValue placeholder={t("severityPlaceholder")} />
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                {SEVERITIES.map((severity) => (
                  <SelectItem key={severity} value={severity}>
                    {severity}
                  </SelectItem>
                ))}
              </SelectGroup>
            </SelectContent>
          </Select>
          <FieldDescription>{t("severityHint")}</FieldDescription>
        </Field>
      )}
    />
  );
}

function SideFields({ side, form, policy }: { side: Side; form: UseFormReturn<FormValues>; policy: AccessPolicy }) {
  const t = useTranslations("accessPolicy.form");
  const values = useWatch({ control: form.control, name: side });
  const errors = form.formState.errors[side];
  const matcher = toMatcher(values);
  const isUnknown = matcher.resources.length > 0 && !isUsedByAnyRole(policy, matcher);
  return (
    <FieldSet className="min-w-0">
      <FieldLegend>{t(side)}</FieldLegend>
      <Controller
        control={form.control}
        name={`${side}.system`}
        render={({ field }) => <SystemField id={`${side}-system`} value={field.value} onChange={field.onChange} />}
      />
      <TextField
        id={`${side}-resources`}
        label={t("resources")}
        placeholder={t("resourcesPlaceholder")}
        error={errors?.resources}
        registration={form.register(`${side}.resources`)}
      />
      <TextField
        id={`${side}-permission`}
        label={t("permission")}
        placeholder={t("permissionPlaceholder")}
        hint={t("anyPermissionHint")}
        error={errors?.permission}
        registration={form.register(`${side}.permission`)}
      />
      {matcher.permission === null && (
        <TextField
          id={`${side}-excluded`}
          label={t("excluded")}
          placeholder={t("excludedPlaceholder")}
          registration={form.register(`${side}.excluded`)}
        />
      )}
      {isUnknown && <p className="text-xs/relaxed text-bc-warning-text">{t("unknownPermission")}</p>}
    </FieldSet>
  );
}

export function SodRuleDialog({ rule, policy, isSaving, error, onSave, onClose }: RuleDialogProps & { rule: SodRule | null }) {
  const t = useTranslations("accessPolicy.form");
  const form = useForm<FormValues>({
    resolver: zodResolver(useMemo(() => buildSchema(t), [t])),
    defaultValues: toFormValues(rule),
  });
  const { register, handleSubmit, formState } = form;
  const ruleId = rule?.rule_id ?? nextSodRuleId(policy.sod_rules);

  const save = ({ first, second, ...values }: FormValues) =>
    onSave(
      withItem(policy, "sod_rules", {
        ...values,
        rule_id: ruleId,
        first: toMatcher(first),
        second: toMatcher(second),
        is_enabled: rule?.is_enabled ?? true,
      }),
    );

  return (
    <RuleFormDialog
      title={rule ? t("editSodTitle", { id: ruleId }) : t("addSodTitle", { id: ruleId })}
      description={t("sodDescription")}
      isSaving={isSaving}
      error={error}
      onSubmit={handleSubmit(save)}
      onClose={onClose}
    >
      <TextField
        id="title"
        label={t("ruleTitle")}
        placeholder={t("ruleTitlePlaceholder")}
        error={formState.errors.title}
        registration={register("title")}
      />
      <SeverityField control={form.control} />
      <div className="grid gap-6 sm:grid-cols-2">
        <SideFields side="first" form={form} policy={policy} />
        <SideFields side="second" form={form} policy={policy} />
      </div>
      <TextField
        id="risk"
        label={t("risk")}
        placeholder={t("riskPlaceholder")}
        isMultiline
        error={formState.errors.risk}
        registration={register("risk")}
      />
      <TextField
        id="remediation"
        label={t("remediation")}
        placeholder={t("remediationPlaceholder")}
        isMultiline
        error={formState.errors.remediation}
        registration={register("remediation")}
      />
    </RuleFormDialog>
  );
}
