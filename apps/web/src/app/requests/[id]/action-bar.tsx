"use client";

import { Check, FlaskConical, Send, Undo2, X } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import { ActionButton, ConfirmedActionButton } from "@/components/action-button";
import { Button } from "@/components/ui/button";
import type { AccessRequest } from "@/lib/types";

export type RequestAction = "dryRun" | "submit" | "approve" | "reject" | "rollback";

const Hint = ({ children }: { children: string }) => <p className="text-sm text-muted-foreground">{children}</p>;

interface ActionBarProps {
  request: AccessRequest;
  isAdmin: boolean;
  hasSession: boolean;
  pendingAction: RequestAction | undefined;
  onAction: (action: RequestAction) => void;
}

export function ActionBar({ request, isAdmin, hasSession, pendingAction, onAction }: ActionBarProps) {
  const t = useTranslations("actionBar");
  if (!hasSession) {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <Hint>{t("noSession")}</Hint>
        <Button variant="outline" size="sm" asChild>
          <Link href="/login">{t("pickRole")}</Link>
        </Button>
      </div>
    );
  }

  const isBusy = pendingAction !== undefined;
  const state = { isDisabled: isBusy };
  const run = (action: RequestAction) => () => onAction(action);
  const isRunning = (action: RequestAction) => pendingAction === action;

  if (request.status === "DRAFT") {
    return <ActionButton icon={FlaskConical} label={t("dryRun")} isRunning={isRunning("dryRun")} onRun={run("dryRun")} {...state} />;
  }

  if (request.status === "DRY_RUN") {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <ActionButton icon={Send} label={t("submit")} isRunning={isRunning("submit")} onRun={run("submit")} {...state} />
        <ActionButton
          icon={FlaskConical}
          label={t("rerunDryRun")}
          variant="outline"
          isRunning={isRunning("dryRun")}
          onRun={run("dryRun")}
          {...state}
        />
      </div>
    );
  }

  if (request.status === "PENDING_HITL") {
    if (!isAdmin) return <Hint>{t("awaitingAdmin")}</Hint>;
    const isBlocked = request.dry_run?.sod_violations.some((violation) => violation.severity === "CRITICAL") ?? false;
    return (
      <div className="flex flex-wrap items-center gap-2">
        <ConfirmedActionButton
          icon={Check}
          label={t("approve")}
          isRunning={isRunning("approve")}
          isDisabled={isBusy || isBlocked}
          confirmTitle={t("approveConfirmTitle")}
          confirmDescription={t("approveConfirmDescription")}
          onConfirm={run("approve")}
        />
        <ActionButton icon={X} label={t("reject")} variant="outline" isRunning={isRunning("reject")} onRun={run("reject")} {...state} />
        {isBlocked && <Hint>{t("blockedBySod")}</Hint>}
      </div>
    );
  }

  if (request.status === "EXECUTED") {
    if (!isAdmin) return <Hint>{t("executedAdminOnly")}</Hint>;
    return (
      <ConfirmedActionButton
        icon={Undo2}
        label={t("rollback")}
        variant="destructive"
        isRunning={isRunning("rollback")}
        confirmTitle={t("rollbackConfirmTitle")}
        confirmDescription={t("rollbackConfirmDescription")}
        onConfirm={run("rollback")}
        {...state}
      />
    );
  }

  return null;
}
