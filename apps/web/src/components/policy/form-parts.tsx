"use client";

import { Save } from "lucide-react";
import { useTranslations } from "next-intl";
import type { FormEventHandler, ReactNode } from "react";
import type { FieldError as FormFieldError, UseFormRegisterReturn } from "react-hook-form";

import { ActionIcon } from "@/components/action-button";
import { ErrorAlert } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { SYSTEM_LABEL } from "@/lib/labels";
import { SYSTEMS, type AccessPolicy, type SystemType } from "@/lib/types";

/** Same limit as MAX_RULE_TEXT_LENGTH on the API. */
export const MAX_RULE_TEXT_LENGTH = 500;

/** What every rule dialog receives. `policy` is the version the person started editing from. */
export interface RuleDialogProps {
  policy: AccessPolicy;
  isSaving: boolean;
  error: unknown;
  onSave: (policy: AccessPolicy) => void;
  onClose: () => void;
}

export function RuleFormDialog({
  title,
  description,
  isSaving,
  error,
  onSubmit,
  onClose,
  children,
}: Pick<RuleDialogProps, "isSaving" | "error" | "onClose"> & {
  title: string;
  description: string;
  onSubmit: FormEventHandler<HTMLFormElement>;
  children: ReactNode;
}) {
  const t = useTranslations("accessPolicy");
  const common = useTranslations("common");
  return (
    <Dialog open onOpenChange={(isOpen) => !isOpen && onClose()}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle className="pr-8 leading-snug">{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        <form onSubmit={onSubmit} className="flex flex-col gap-5" noValidate>
          {children}
          {error ? <ErrorAlert title={t("saveFailed")} error={error} /> : null}
          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="outline">{common("cancel")}</Button>
            </DialogClose>
            <Button type="submit" disabled={isSaving}>
              <ActionIcon icon={Save} isRunning={isSaving} />
              {t("saveToDraft")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

interface TextFieldProps {
  id: string;
  label: string;
  placeholder: string;
  hint?: string;
  error?: FormFieldError;
  isReadOnly?: boolean;
  isMultiline?: boolean;
  registration: UseFormRegisterReturn;
}

export function TextField({ id, label, placeholder, hint, error, isReadOnly, isMultiline, registration }: TextFieldProps) {
  const Control = isMultiline ? Textarea : Input;
  return (
    <Field data-invalid={Boolean(error)}>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      <Control id={id} placeholder={placeholder} aria-invalid={Boolean(error)} readOnly={isReadOnly} {...registration} />
      {hint && <FieldDescription>{hint}</FieldDescription>}
      {error && <FieldError errors={[error]} />}
    </Field>
  );
}

export function SystemField({ id, value, onChange }: { id: string; value: SystemType; onChange: (value: string) => void }) {
  const t = useTranslations("accessPolicy.form");
  return (
    <Field>
      <FieldLabel htmlFor={id}>{t("system")}</FieldLabel>
      <Select value={value} onValueChange={onChange}>
        <SelectTrigger id={id} className="w-full">
          <SelectValue placeholder={t("systemPlaceholder")} />
        </SelectTrigger>
        <SelectContent>
          <SelectGroup>
            {SYSTEMS.map((system) => (
              <SelectItem key={system} value={system}>
                {SYSTEM_LABEL[system]}
              </SelectItem>
            ))}
          </SelectGroup>
        </SelectContent>
      </Select>
    </Field>
  );
}
