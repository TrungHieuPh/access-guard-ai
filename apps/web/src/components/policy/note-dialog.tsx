"use client";

import type { LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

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
import { Field, FieldLabel } from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";

import { MAX_RULE_TEXT_LENGTH } from "./form-parts";

export type NotedAction = "submit" | "approve" | "reject";

interface NoteDialogProps {
  action: NotedAction;
  icon: LucideIcon;
  number: number;
  isRunning: boolean;
  error: unknown;
  onConfirm: (note: string) => void;
  onClose: () => void;
}

/** Confirms submit, approve or reject, with the words that go to the audit log. Only approving may be wordless. */
export function NoteDialog({ action, icon, number, isRunning, error, onConfirm, onClose }: NoteDialogProps) {
  const t = useTranslations(`accessPolicy.noteDialog.${action}`);
  const common = useTranslations("common");
  const [note, setNote] = useState("");
  const isNoteMissing = action !== "approve" && note.trim() === "";
  return (
    <Dialog open onOpenChange={(isOpen) => !isOpen && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle className="pr-8 leading-snug">{t("title", { number })}</DialogTitle>
          <DialogDescription>{t("description")}</DialogDescription>
        </DialogHeader>
        <Field>
          <FieldLabel htmlFor="policy-note">{t("noteLabel")}</FieldLabel>
          <Textarea
            id="policy-note"
            value={note}
            maxLength={MAX_RULE_TEXT_LENGTH}
            placeholder={t("notePlaceholder")}
            onChange={(event) => setNote(event.target.value)}
          />
        </Field>
        {error ? <ErrorAlert title={t("failed")} error={error} /> : null}
        <DialogFooter>
          <DialogClose asChild>
            <Button variant="outline">{common("cancel")}</Button>
          </DialogClose>
          <Button disabled={isRunning || isNoteMissing} onClick={() => onConfirm(note.trim())}>
            <ActionIcon icon={icon} isRunning={isRunning} />
            {t("confirm")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
