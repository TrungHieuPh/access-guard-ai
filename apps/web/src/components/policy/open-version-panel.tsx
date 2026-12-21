"use client";

import { Check, Send, Trash2, Undo2, X, type LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { ActionButton, ConfirmedActionButton } from "@/components/action-button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { PolicyVersion } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";

import { NoteDialog, type NotedAction } from "./note-dialog";
import { PolicyChanges } from "./policy-changes";
import { PolicyImpact, usePolicyImpact } from "./policy-impact";
import { PolicyStatusBadge } from "./policy-status-badge";
import type { PolicyAction, PolicyActions } from "./use-policy-actions";

const NOTED_ACTION_ICON: Record<NotedAction, LucideIcon> = { submit: Send, approve: Check, reject: X };

interface OpenVersionPanelProps {
  version: PolicyVersion;
  isEditor: boolean;
  canReview: boolean;
  actions: PolicyActions;
}

interface VersionActionsProps extends OpenVersionPanelProps {
  onAskNote: (action: NotedAction) => void;
}

function useButtonState({ runningAction }: PolicyActions) {
  return (action: PolicyAction) => ({ isRunning: runningAction === action, isDisabled: runningAction !== undefined });
}

function DraftActions({ version, isEditor, actions, onAskNote }: VersionActionsProps) {
  const t = useTranslations("accessPolicy.open");
  const buttonState = useButtonState(actions);
  if (!isEditor) return <p className="text-sm text-muted-foreground">{t("draftHint")}</p>;
  const submitState = buttonState("submit");
  const hasNoChanges = version.changes.length === 0;
  return (
    <>
      <ActionButton
        icon={Send}
        label={t("submit")}
        {...submitState}
        isDisabled={submitState.isDisabled || hasNoChanges}
        onRun={() => onAskNote("submit")}
      />
      <ConfirmedActionButton
        icon={Trash2}
        label={t("discard")}
        variant="outline"
        {...buttonState("discard")}
        confirmTitle={t("discardConfirmTitle", { number: version.number })}
        confirmDescription={t("discardConfirmDescription")}
        onConfirm={() => actions.perform({ action: "discard", run: () => api.discardPolicy(version) })}
      />
    </>
  );
}

function PendingActions({ version, isEditor, canReview, actions, onAskNote }: VersionActionsProps) {
  const t = useTranslations("accessPolicy.open");
  const buttonState = useButtonState(actions);
  // Nobody approves before the impact is on the screen.
  const { isSuccess: isImpactShown } = usePolicyImpact(version);
  const approveState = buttonState("approve");
  return (
    <>
      {canReview ? (
        <>
          <ActionButton
            icon={Check}
            label={t("approve")}
            {...approveState}
            isDisabled={approveState.isDisabled || !isImpactShown}
            onRun={() => onAskNote("approve")}
          />
          <ActionButton
            icon={X}
            label={t("reject")}
            variant="outline"
            {...buttonState("reject")}
            onRun={() => onAskNote("reject")}
          />
        </>
      ) : (
        <p className="text-sm text-muted-foreground">{t("secondPersonHint")}</p>
      )}
      {isEditor && (
        <ActionButton
          icon={Undo2}
          label={t("withdraw")}
          variant="outline"
          {...buttonState("withdraw")}
          onRun={() => actions.perform({ action: "withdraw", run: () => api.withdrawPolicy(version) })}
        />
      )}
    </>
  );
}

const runNotedAction = (action: NotedAction, version: PolicyVersion, note: string) => {
  if (action === "submit") return api.submitPolicy(version, note);
  if (action === "reject") return api.rejectPolicy(version, note);
  return api.approvePolicy(version, note || null);
};

function VersionOrigin({ version }: { version: PolicyVersion }) {
  const t = useTranslations("accessPolicy.open");
  const formatDateTime = useFormatDateTime();
  const isPending = version.status === "PENDING_APPROVAL";
  const name = (isPending ? version.submitted_by : version.created_by) ?? "";
  const at = formatDateTime((isPending ? version.submitted_at : version.updated_at) ?? "");
  return (
    <CardDescription className="flex flex-col gap-1">
      <span>{isPending ? t("submittedBy", { name, at }) : t("draftedBy", { name, at })}</span>
      {version.restored_from && <span>{t("restoredFrom", { number: version.restored_from })}</span>}
      {isPending && version.change_note && <span className="text-foreground">{t("reason", { note: version.change_note })}</span>}
    </CardDescription>
  );
}

/** The change being drafted or waiting for approval: what changes, who it affects, and the next step. */
export function OpenVersionPanel(props: OpenVersionPanelProps) {
  const t = useTranslations("accessPolicy.open");
  const { version, actions } = props;
  // The version is kept as it was when the dialog opened: that is the text the person decided on.
  const [asked, setAsked] = useState<{ action: NotedAction; version: PolicyVersion } | null>(null);
  const isPending = version.status === "PENDING_APPROVAL";
  const Actions = isPending ? PendingActions : DraftActions;

  const askNote = (action: NotedAction) => {
    actions.clear();
    setAsked({ action, version });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-3">
          {isPending ? t("pendingTitle", { number: version.number }) : t("draftTitle", { number: version.number })}
          <PolicyStatusBadge status={version.status} />
        </CardTitle>
        <VersionOrigin version={version} />
      </CardHeader>
      <CardContent className="grid gap-8 lg:grid-cols-2">
        <section className="flex min-w-0 flex-col gap-3">
          <h3 className="text-sm font-semibold">{t("changesTitle", { count: version.changes.length })}</h3>
          <PolicyChanges changes={version.changes} />
        </section>
        <section className="flex min-w-0 flex-col gap-3">
          <h3 className="text-sm font-semibold">{t("impactTitle")}</h3>
          <PolicyImpact version={version} />
        </section>
      </CardContent>
      <CardFooter className="flex-wrap gap-2">
        <Actions {...props} onAskNote={askNote} />
      </CardFooter>
      {asked && (
        <NoteDialog
          action={asked.action}
          icon={NOTED_ACTION_ICON[asked.action]}
          number={asked.version.number}
          isRunning={actions.runningAction === asked.action}
          error={actions.failure?.error}
          onClose={() => setAsked(null)}
          onConfirm={(note) =>
            actions.perform(
              { action: asked.action, run: () => runNotedAction(asked.action, asked.version, note) },
              () => setAsked(null),
            )
          }
        />
      )}
    </Card>
  );
}
