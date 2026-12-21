"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useMemo } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { findItem, itemKey, withItem } from "@/lib/policy-draft";
import { SYSTEMS, type AccessPolicy, type HighRiskEntitlement, type SystemType } from "@/lib/types";

import { MAX_RULE_TEXT_LENGTH, RuleFormDialog, SystemField, TextField, type RuleDialogProps } from "./form-parts";

type FormT = ReturnType<typeof useTranslations<"accessPolicy.form">>;

interface FormValues {
  system: SystemType;
  resource: string;
  permission: string;
}

function buildSchema(t: FormT, policy: AccessPolicy) {
  const text = z.string().trim().max(MAX_RULE_TEXT_LENGTH, t("tooLong", { max: MAX_RULE_TEXT_LENGTH }));
  return z
    .object({ system: z.enum(SYSTEMS), resource: text, permission: text })
    .refine(({ resource, permission }) => resource || permission, { message: t("highRiskTooWide"), path: ["permission"] })
    .refine((values) => !findItem(policy, "high_risk_entitlements", itemKey("high_risk_entitlements", toEntitlement(values))), {
      message: t("duplicateHighRisk"),
      path: ["permission"],
    });
}

const toEntitlement = ({ system, resource, permission }: FormValues): HighRiskEntitlement => ({
  system,
  resource: resource || null,
  permission: permission || null,
  is_enabled: true,
});

export function HighRiskDialog({ policy, isSaving, error, onSave, onClose }: RuleDialogProps) {
  const t = useTranslations("accessPolicy.form");
  const { control, register, handleSubmit, formState } = useForm<FormValues>({
    resolver: zodResolver(useMemo(() => buildSchema(t, policy), [t, policy])),
    defaultValues: { system: "ERP", resource: "", permission: "" },
  });
  return (
    <RuleFormDialog
      title={t("addHighRiskTitle")}
      description={t("highRiskDescription")}
      isSaving={isSaving}
      error={error}
      onSubmit={handleSubmit((values) => onSave(withItem(policy, "high_risk_entitlements", toEntitlement(values))))}
      onClose={onClose}
    >
      <Controller
        control={control}
        name="system"
        render={({ field }) => <SystemField id="system" value={field.value} onChange={field.onChange} />}
      />
      <TextField
        id="resource"
        label={t("resource")}
        placeholder={t("resourcePlaceholder")}
        hint={t("anyResourceHint")}
        error={formState.errors.resource}
        registration={register("resource")}
      />
      <TextField
        id="permission"
        label={t("permission")}
        placeholder={t("permissionPlaceholder")}
        hint={t("anyPermissionHint")}
        error={formState.errors.permission}
        registration={register("permission")}
      />
    </RuleFormDialog>
  );
}
