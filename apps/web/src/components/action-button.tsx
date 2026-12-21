"use client";

import type { LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ComponentProps } from "react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";

type ButtonVariant = ComponentProps<typeof Button>["variant"];

interface ActionButtonProps {
  icon: LucideIcon;
  label: string;
  variant?: ButtonVariant;
  isRunning: boolean;
  isDisabled: boolean;
}

export function ActionIcon({ icon: Icon, isRunning }: { icon: LucideIcon; isRunning: boolean }) {
  return isRunning ? <Spinner data-icon="inline-start" /> : <Icon data-icon="inline-start" />;
}

export function ActionButton({ icon, label, variant, isRunning, isDisabled, onRun }: ActionButtonProps & { onRun: () => void }) {
  return (
    <Button variant={variant} disabled={isDisabled} onClick={onRun}>
      <ActionIcon icon={icon} isRunning={isRunning} />
      {label}
    </Button>
  );
}

/** A state-mutating action the person has to confirm before it runs. */
export function ConfirmedActionButton({
  icon,
  label,
  variant,
  isRunning,
  isDisabled,
  confirmTitle,
  confirmDescription,
  onConfirm,
}: ActionButtonProps & { confirmTitle: string; confirmDescription: string; onConfirm: () => void }) {
  const t = useTranslations("common");
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant={variant} disabled={isDisabled}>
          <ActionIcon icon={icon} isRunning={isRunning} />
          {label}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{confirmTitle}</AlertDialogTitle>
          <AlertDialogDescription>{confirmDescription}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>{t("cancel")}</AlertDialogCancel>
          <AlertDialogAction onClick={onConfirm}>{label}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
