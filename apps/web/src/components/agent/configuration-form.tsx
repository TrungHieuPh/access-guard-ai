"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Save, UserCheck } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo } from "react";
import { Controller, useForm, type Control } from "react-hook-form";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
import { Switch } from "@/components/ui/switch";
import type { AgentOverview, AgentTool, AgentToolName, HumanOnlyAction, UpdateAgentConfigurationInput } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";

type FormControl = Control<UpdateAgentConfigurationInput>;

interface ConfigurationFormProps {
  overview: AgentOverview;
  canEdit: boolean;
  isSaving: boolean;
  onSave: (input: UpdateAgentConfigurationInput) => void;
}

function useConfigurationSchema(min: number, max: number) {
  const t = useTranslations("agentAdmin");
  return useMemo(() => {
    const rangeError = t("maxToolCallsInvalid", { min, max });
    return z.object({
      is_enabled: z.boolean(),
      can_create_drafts: z.boolean(),
      model: z.string(),
      max_tool_calls: z.number(rangeError).int(rangeError).min(min, rangeError).max(max, rangeError),
      enabled_tools: z.array(z.custom<AgentToolName>()),
    });
  }, [t, min, max]);
}

function SwitchField({
  id,
  label,
  description,
  isRequired = false,
  isDisabled,
  isChecked,
  onChange,
}: {
  id: string;
  label: string;
  description: string;
  isRequired?: boolean;
  isDisabled: boolean;
  isChecked: boolean;
  onChange: (isChecked: boolean) => void;
}) {
  const t = useTranslations("agentAdmin");
  return (
    <Field orientation="horizontal">
      <FieldContent>
        <FieldLabel htmlFor={id}>
          {label}
          {isRequired && <Badge variant="secondary">{t("required")}</Badge>}
        </FieldLabel>
        <FieldDescription>{description}</FieldDescription>
      </FieldContent>
      <Switch id={id} checked={isChecked} disabled={isDisabled} onCheckedChange={onChange} />
    </Field>
  );
}

function BehaviourFields({ control, isDisabled }: { control: FormControl; isDisabled: boolean }) {
  const t = useTranslations("agentAdmin");
  return (
    <>
      <Controller
        control={control}
        name="is_enabled"
        render={({ field }) => (
          <SwitchField
            id="is_enabled"
            label={t("isEnabled")}
            description={t("isEnabledHint")}
            isDisabled={isDisabled}
            isChecked={field.value}
            onChange={field.onChange}
          />
        )}
      />
      <Controller
        control={control}
        name="can_create_drafts"
        render={({ field }) => (
          <SwitchField
            id="can_create_drafts"
            label={t("canCreateDrafts")}
            description={t("canCreateDraftsHint")}
            isDisabled={isDisabled}
            isChecked={field.value}
            onChange={field.onChange}
          />
        )}
      />
    </>
  );
}

function ModelField({ control, models, isDisabled }: { control: FormControl; models: string[]; isDisabled: boolean }) {
  const t = useTranslations("agentAdmin");
  return (
    <Controller
      control={control}
      name="model"
      render={({ field }) => (
        <Field data-disabled={isDisabled}>
          <FieldLabel htmlFor="model">{t("model")}</FieldLabel>
          <Select value={field.value} disabled={isDisabled} onValueChange={field.onChange}>
            <SelectTrigger id="model" className="w-full" onBlur={field.onBlur}>
              <SelectValue placeholder={t("modelPlaceholder")} />
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                {models.map((model) => (
                  <SelectItem key={model} value={model}>
                    {model}
                  </SelectItem>
                ))}
              </SelectGroup>
            </SelectContent>
          </Select>
          <FieldDescription>{t("modelHint")}</FieldDescription>
        </Field>
      )}
    />
  );
}

function ToolFields({ control, tools, isDisabled }: { control: FormControl; tools: AgentTool[]; isDisabled: boolean }) {
  const t = useTranslations("agentAdmin");
  const toolText = useTranslations("agentTool");
  return (
    <Controller
      control={control}
      name="enabled_tools"
      render={({ field }) => (
        <FieldSet>
          <FieldLegend>{t("toolsTitle")}</FieldLegend>
          <FieldDescription>{t("toolsDescription")}</FieldDescription>
          {tools.map(({ name, is_required }) => (
            <SwitchField
              key={name}
              id={`tool-${name}`}
              label={toolText(`${name}.name`)}
              description={toolText(`${name}.description`)}
              isRequired={is_required}
              isDisabled={isDisabled || is_required}
              isChecked={field.value.includes(name)}
              onChange={(isChecked) =>
                field.onChange(isChecked ? [...field.value, name] : field.value.filter((enabled) => enabled !== name))
              }
            />
          ))}
        </FieldSet>
      )}
    />
  );
}

function HumanOnlyActions({ actions }: { actions: HumanOnlyAction[] }) {
  const t = useTranslations("agentAdmin");
  return (
    <aside className="flex flex-col gap-3 self-start rounded-bc-xl border p-5">
      <h2 className="font-heading text-sm font-semibold">{t("humanOnlyTitle")}</h2>
      <p className="text-xs/relaxed text-muted-foreground">{t("humanOnlyDescription")}</p>
      <ul className="flex flex-col gap-2 text-sm">
        {actions.map((action) => (
          <li key={action} className="flex items-center gap-2">
            <UserCheck className="size-4 shrink-0 text-muted-foreground" aria-hidden />
            {t(`humanOnly.${action}`)}
          </li>
        ))}
      </ul>
    </aside>
  );
}

function LastUpdate({ overview }: { overview: AgentOverview }) {
  const t = useTranslations("agentAdmin");
  const formatDateTime = useFormatDateTime();
  const { updated_by, updated_at } = overview.configuration;
  return (
    <p className="text-xs text-muted-foreground">
      {updated_by && updated_at ? t("updatedBy", { name: updated_by, at: formatDateTime(updated_at) }) : t("neverUpdated")}
    </p>
  );
}

export function ConfigurationForm({ overview, canEdit, isSaving, onSave }: ConfigurationFormProps) {
  const t = useTranslations("agentAdmin");
  const range = { min: overview.min_tool_calls, max: overview.max_tool_calls };
  const { is_enabled, can_create_drafts, model, max_tool_calls, enabled_tools } = overview.configuration;
  const { register, handleSubmit, control, formState } = useForm<UpdateAgentConfigurationInput>({
    resolver: zodResolver(useConfigurationSchema(range.min, range.max)),
    defaultValues: { is_enabled, can_create_drafts, model, max_tool_calls, enabled_tools },
  });
  const limitError = formState.errors.max_tool_calls;

  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]">
      <form onSubmit={handleSubmit(onSave)} className="flex max-w-2xl flex-col gap-6">
        <FieldGroup>
          <BehaviourFields control={control} isDisabled={!canEdit} />
          <div className="grid gap-4 sm:grid-cols-2">
            <ModelField control={control} models={overview.available_models} isDisabled={!canEdit} />
            <Field data-invalid={Boolean(limitError)} data-disabled={!canEdit}>
              <FieldLabel htmlFor="max_tool_calls">{t("maxToolCalls")}</FieldLabel>
              <Input
                id="max_tool_calls"
                type="number"
                placeholder={t("maxToolCallsPlaceholder")}
                aria-invalid={Boolean(limitError)}
                // `readOnly`, not `disabled`: react-hook-form drops the value of a disabled input.
                readOnly={!canEdit}
                {...register("max_tool_calls", { valueAsNumber: true })}
              />
              <FieldDescription>{t("maxToolCallsHint", range)}</FieldDescription>
              {limitError && <FieldError errors={[limitError]} />}
            </Field>
          </div>
          <ToolFields control={control} tools={overview.tools} isDisabled={!canEdit} />
        </FieldGroup>
        <div className="flex flex-wrap items-center gap-4">
          {canEdit && (
            <Button type="submit" disabled={isSaving || !formState.isDirty}>
              {isSaving ? <Spinner data-icon="inline-start" /> : <Save data-icon="inline-start" />}
              {t("save")}
            </Button>
          )}
          <LastUpdate overview={overview} />
        </div>
      </form>
      <HumanOnlyActions actions={overview.forbidden_actions} />
    </div>
  );
}
