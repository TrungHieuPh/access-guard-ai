"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, UserMinus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Controller, useForm, useWatch, type Control } from "react-hook-form";
import { z } from "zod";

import { EmployeePicker } from "@/components/employee-picker";
import { PageHeader } from "@/components/page-header";
import { ErrorAlert } from "@/components/query-state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Field,
  FieldContent,
  FieldDescription,
  FieldError,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSet,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { api } from "@/lib/api";
import type { Employee, RequestType } from "@/lib/types";

const REQUEST_TYPES = ["ONBOARDING", "INTERNAL_TRANSFER", "OFFBOARDING"] as const satisfies readonly RequestType[];
const REASON_MAX_LENGTH = 500;

type FormT = ReturnType<typeof useTranslations<"requestForm">>;

const buildSchema = (t: FormT) =>
  z
    .object({
      type: z.enum(REQUEST_TYPES),
      employee_id: z.string().min(1, t("errors.employeeRequired")),
      to_department: z.string(),
      to_title: z.string(),
      handover_keep_old_access: z.boolean(),
      reason: z.string().max(REASON_MAX_LENGTH, t("errors.reasonTooLong", { max: REASON_MAX_LENGTH })),
    })
    .refine((values) => values.type === "OFFBOARDING" || (values.to_department && values.to_title), {
      message: t("errors.roleRequired"),
      path: ["to_title"],
    });

type FormValues = z.infer<ReturnType<typeof buildSchema>>;
type FormControl = Control<FormValues>;

function RequestTypeField({ control }: { control: FormControl }) {
  const t = useTranslations("requestForm");
  const typeLabel = useTranslations("requestType");
  return (
    <Controller
      control={control}
      name="type"
      render={({ field }) => (
        <FieldSet>
          <FieldLegend variant="label">{t("type")}</FieldLegend>
          <ToggleGroup
            type="single"
            variant="outline"
            spacing={0}
            value={field.value}
            // Radix sends "" when the active item is pressed again; a request always has a type.
            onValueChange={(value) => value && field.onChange(value)}
          >
            {REQUEST_TYPES.map((type) => (
              <ToggleGroupItem key={type} value={type}>
                {typeLabel(type)}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
        </FieldSet>
      )}
    />
  );
}

function EmployeeField({
  control,
  selected,
  onSelected,
}: {
  control: FormControl;
  selected: Employee | null;
  onSelected: (employee: Employee) => void;
}) {
  const t = useTranslations("requestForm");
  return (
    <Controller
      control={control}
      name="employee_id"
      render={({ field, fieldState }) => (
        <Field data-invalid={fieldState.invalid}>
          <FieldLabel htmlFor={field.name}>{t("employee")}</FieldLabel>
          <EmployeePicker
            id={field.name}
            selected={selected}
            isInvalid={fieldState.invalid}
            onBlur={field.onBlur}
            onSelect={(employee) => {
              field.onChange(employee.id);
              onSelected(employee);
            }}
          />
          {fieldState.error && <FieldError errors={[fieldState.error]} />}
        </Field>
      )}
    />
  );
}

function SelectField({
  control,
  name,
  label,
  placeholder,
  options,
  isDisabled = false,
  onValueChanged,
}: {
  control: FormControl;
  name: "to_department" | "to_title";
  label: string;
  placeholder: string;
  options: { value: string; label: string }[];
  isDisabled?: boolean;
  onValueChanged?: () => void;
}) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => (
        <Field data-invalid={fieldState.invalid} data-disabled={isDisabled}>
          <FieldLabel htmlFor={name}>{label}</FieldLabel>
          <Select
            value={field.value}
            disabled={isDisabled}
            onValueChange={(value) => {
              field.onChange(value);
              onValueChanged?.();
            }}
          >
            <SelectTrigger id={name} aria-invalid={fieldState.invalid} className="w-full" onBlur={field.onBlur}>
              <SelectValue placeholder={placeholder} />
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                {options.map((option) => (
                  <SelectItem key={option.value} value={option.value}>
                    {option.label}
                  </SelectItem>
                ))}
              </SelectGroup>
            </SelectContent>
          </Select>
          {fieldState.error && <FieldError errors={[fieldState.error]} />}
        </Field>
      )}
    />
  );
}

export default function NewRequestPage() {
  const t = useTranslations("requestForm");
  const tCommon = useTranslations("common");
  const schema = useMemo(() => buildSchema(t), [t]);
  const router = useRouter();
  const queryClient = useQueryClient();
  const [employee, setEmployee] = useState<Employee | null>(null);
  const roles = useQuery({ queryKey: ["roles"], queryFn: api.listRoles });

  const { register, handleSubmit, control, setValue, formState } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      type: "ONBOARDING",
      employee_id: "",
      to_department: "",
      to_title: "",
      handover_keep_old_access: false,
      reason: "",
    },
  });

  const create = useMutation({
    mutationFn: (values: FormValues) =>
      api.createRequest({
        type: values.type,
        employee_id: values.employee_id,
        to_role: values.type === "OFFBOARDING" ? null : { department: values.to_department, title: values.to_title },
        handover_keep_old_access: values.type === "INTERNAL_TRANSFER" && values.handover_keep_old_access,
        reason: values.reason.trim() || null,
      }),
    onSuccess: (request) => {
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      router.push(`/requests/${request.id}`);
    },
  });

  const [type, department] = useWatch({ control, name: ["type", "to_department"] });
  const departmentOptions = [...new Set(roles.data?.map((role) => role.department))].map((name) => ({ value: name, label: name }));
  const titleOptions =
    roles.data?.filter((role) => role.department === department).map((role) => ({ value: role.title, label: role.title })) ?? [];
  const currentRole = type === "ONBOARDING" || !employee ? "" : `${employee.department} / ${employee.title}`;
  const currentRolePlaceholder = type === "ONBOARDING" ? t("currentRoleNewHire") : t("currentRoleAuto");

  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />

      {roles.error && <ErrorAlert title={t("lookupError")} error={roles.error} />}

      <Card className="max-w-2xl">
        <form onSubmit={handleSubmit((values) => create.mutate(values))} className="flex flex-col gap-4">
          <CardContent className="pt-6">
            <FieldGroup>
              <RequestTypeField control={control} />

              <EmployeeField control={control} selected={employee} onSelected={setEmployee} />

              <Field>
                <FieldLabel htmlFor="current_role">{t("currentRole")}</FieldLabel>
                <Input id="current_role" value={currentRole} placeholder={currentRolePlaceholder} readOnly />
              </Field>

              {type === "OFFBOARDING" ? (
                <Alert>
                  <UserMinus />
                  <AlertTitle>{t("offboardingTitle")}</AlertTitle>
                  <AlertDescription>{t("offboardingDescription")}</AlertDescription>
                </Alert>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  <SelectField
                    control={control}
                    name="to_department"
                    label={t("toDepartment")}
                    placeholder={t("toDepartmentPlaceholder")}
                    options={departmentOptions}
                    onValueChanged={() => setValue("to_title", "")}
                  />
                  <SelectField
                    control={control}
                    name="to_title"
                    label={t("toTitle")}
                    placeholder={department ? t("toTitlePlaceholder") : t("toTitleNeedsDepartment")}
                    options={titleOptions}
                    isDisabled={!department}
                  />
                </div>
              )}

              {type === "INTERNAL_TRANSFER" && (
                <Controller
                  control={control}
                  name="handover_keep_old_access"
                  render={({ field }) => (
                    <Field orientation="horizontal">
                      <Checkbox
                        id="handover_keep_old_access"
                        checked={field.value}
                        onCheckedChange={(checked) => field.onChange(checked === true)}
                      />
                      <FieldContent>
                        <FieldLabel htmlFor="handover_keep_old_access">{t("keepOldAccess")}</FieldLabel>
                        <FieldDescription>{t("keepOldAccessHint")}</FieldDescription>
                      </FieldContent>
                    </Field>
                  )}
                />
              )}

              <Field data-invalid={Boolean(formState.errors.reason)}>
                <FieldLabel htmlFor="reason">{t("reason")}</FieldLabel>
                <Textarea
                  id="reason"
                  rows={3}
                  placeholder={t("reasonPlaceholder")}
                  aria-invalid={Boolean(formState.errors.reason)} {...register("reason")} />
                {formState.errors.reason && <FieldError errors={[formState.errors.reason]} />}
              </Field>

              {create.error && <ErrorAlert title={t("createFailed")} error={create.error} />}
            </FieldGroup>
          </CardContent>
          <CardFooter className="gap-2">
            <Button type="submit" disabled={create.isPending}>
              {create.isPending ? <Spinner data-icon="inline-start" /> : <Plus data-icon="inline-start" />}
              {t("submit")}
            </Button>
            <Button type="button" variant="outline" onClick={() => router.back()}>
              {tCommon("cancel")}
            </Button>
          </CardFooter>
        </form>
      </Card>
    </>
  );
}
