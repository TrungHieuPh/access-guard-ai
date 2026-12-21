"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Plus, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo } from "react";
import { Controller, useFieldArray, useForm, type UseFormReturn } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { FieldDescription, FieldError, FieldLegend, FieldSet } from "@/components/ui/field";
import { entitlementLabel, formatJobRole } from "@/lib/labels";
import { findItem, joinList, roleKey, splitList, withItem } from "@/lib/policy-draft";
import { SYSTEMS, type AccessPolicy, type Entitlement, type RoleBaseline } from "@/lib/types";

import { MAX_RULE_TEXT_LENGTH, RuleFormDialog, SystemField, TextField, type RuleDialogProps } from "./form-parts";

type FormT = ReturnType<typeof useTranslations<"accessPolicy.form">>;

const EMPTY_PERMISSION: Entitlement = { system: "GOOGLE_WORKSPACE", resource: "", permission: "" };

/** `takenRoles` are the roles a new one must not repeat; empty when editing, because the name is fixed. */
function buildSchema(t: FormT, takenRoles: AccessPolicy | null) {
  const text = z.string().trim().min(1, t("requiredText")).max(MAX_RULE_TEXT_LENGTH, t("tooLong", { max: MAX_RULE_TEXT_LENGTH }));
  return z
    .object({
      department: text,
      title: text,
      aliases: z.string(),
      permissions: z
        .array(z.object({ system: z.enum(SYSTEMS), resource: text, permission: text }))
        .min(1, t("permissionsRequired"))
        .refine((items) => new Set(items.map(entitlementLabel)).size === items.length, t("duplicatePermission")),
    })
    .refine((role) => !takenRoles || !findItem(takenRoles, "role_baselines", roleKey(role)), {
      message: t("duplicateRole"),
      path: ["title"],
    });
}

type FormValues = z.infer<ReturnType<typeof buildSchema>>;

function PermissionFields({ form }: { form: UseFormReturn<FormValues> }) {
  const t = useTranslations("accessPolicy.form");
  const { fields, append, remove } = useFieldArray({ control: form.control, name: "permissions" });
  const errors = form.formState.errors.permissions;
  const listError = errors?.root ?? (errors?.message ? { message: errors.message } : undefined);
  return (
    <FieldSet className="min-w-0">
      <FieldLegend>{t("permissions")}</FieldLegend>
      <FieldDescription>{t("permissionsHint")}</FieldDescription>
      <ul className="flex flex-col gap-4">
        {fields.map((row, index) => (
          <li key={row.id} className="grid items-start gap-3 border-b pb-4 last:border-b-0 sm:grid-cols-[1fr_1fr_1fr_auto]">
            <Controller
              control={form.control}
              name={`permissions.${index}.system`}
              render={({ field }) => (
                <SystemField id={`permission-${index}-system`} value={field.value} onChange={field.onChange} />
              )}
            />
            <TextField
              id={`permission-${index}-resource`}
              label={t("resource")}
              placeholder={t("resourcePlaceholder")}
              error={errors?.[index]?.resource}
              registration={form.register(`permissions.${index}.resource`)}
            />
            <TextField
              id={`permission-${index}-name`}
              label={t("permission")}
              placeholder={t("permissionPlaceholder")}
              error={errors?.[index]?.permission}
              registration={form.register(`permissions.${index}.permission`)}
            />
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              className="sm:mt-6"
              aria-label={t("removePermission", { position: index + 1 })}
              onClick={() => remove(index)}
            >
              <Trash2 />
            </Button>
          </li>
        ))}
      </ul>
      {listError && <FieldError errors={[listError]} />}
      <Button type="button" variant="outline" size="sm" className="self-start" onClick={() => append(EMPTY_PERMISSION)}>
        <Plus data-icon="inline-start" />
        {t("addPermission")}
      </Button>
    </FieldSet>
  );
}

export function RoleBaselineDialog({
  baseline,
  policy,
  isSaving,
  error,
  onSave,
  onClose,
}: RuleDialogProps & { baseline: RoleBaseline | null }) {
  const t = useTranslations("accessPolicy.form");
  const isExisting = baseline !== null;
  const form = useForm<FormValues>({
    resolver: zodResolver(useMemo(() => buildSchema(t, isExisting ? null : policy), [t, isExisting, policy])),
    defaultValues: {
      department: baseline?.department ?? "",
      title: baseline?.title ?? "",
      aliases: joinList(baseline?.aliases ?? []),
      permissions: baseline?.permissions ?? [EMPTY_PERMISSION],
    },
  });
  const { register, handleSubmit, formState } = form;

  const save = ({ aliases, ...values }: FormValues) =>
    onSave(
      withItem(policy, "role_baselines", {
        ...values,
        aliases: splitList(aliases),
        is_enabled: baseline?.is_enabled ?? true,
      }),
    );

  return (
    <RuleFormDialog
      title={isExisting ? t("editRoleTitle", { role: formatJobRole(baseline) }) : t("addRoleTitle")}
      description={t("roleDescription")}
      isSaving={isSaving}
      error={error}
      onSubmit={handleSubmit(save)}
      onClose={onClose}
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <TextField
          id="department"
          label={t("department")}
          placeholder={t("departmentPlaceholder")}
          isReadOnly={isExisting}
          error={formState.errors.department}
          registration={register("department")}
        />
        <TextField
          id="title"
          label={t("jobTitle")}
          placeholder={t("jobTitlePlaceholder")}
          isReadOnly={isExisting}
          error={formState.errors.title}
          registration={register("title")}
        />
      </div>
      <TextField
        id="aliases"
        label={t("aliases")}
        placeholder={t("aliasesPlaceholder")}
        hint={t("aliasesHint")}
        registration={register("aliases")}
      />
      <PermissionFields form={form} />
    </RuleFormDialog>
  );
}
