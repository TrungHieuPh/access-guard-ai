"use client";

import { useQuery } from "@tanstack/react-query";
import { CircleCheck, Lock, Scale } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { PageHeader } from "@/components/page-header";
import { HighRiskDialog } from "@/components/policy/high-risk-dialog";
import type { RuleDialogProps } from "@/components/policy/form-parts";
import { OpenVersionPanel } from "@/components/policy/open-version-panel";
import { PolicyRules, type PolicyDialog } from "@/components/policy/policy-rules";
import { RoleBaselineDialog } from "@/components/policy/role-baseline-dialog";
import { SodRuleDialog } from "@/components/policy/sod-rule-dialog";
import { usePolicyActions, type PolicyActions } from "@/components/policy/use-policy-actions";
import { VersionHistory } from "@/components/policy/version-history";
import { ErrorAlert, QueryState } from "@/components/query-state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";
import type { AccessPolicy, PolicyOverview, PolicyVersion } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";

const TABS = ["rules", "history"] as const;
type Tab = (typeof TABS)[number];

/** The text a dialog was opened on. Saving sends its revision, so an edit made elsewhere meanwhile is not lost. */
interface EditBase {
  policy: AccessPolicy;
  revision: number | null;
}

type OpenDialog = PolicyDialog & { base: EditBase };

export default function PolicyPage() {
  const t = useTranslations("accessPolicy");
  const { data: overview, isPending, error } = useQuery({ queryKey: ["policy-overview"], queryFn: api.getPolicyOverview });
  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />
      {overview ? <PolicyWorkspace overview={overview} /> : <QueryState isPending={isPending} error={error} />}
    </>
  );
}

function ActiveVersionAlert({ version }: { version: PolicyVersion }) {
  const t = useTranslations("accessPolicy");
  const formatDateTime = useFormatDateTime();
  const { reviewed_by: name, reviewed_at: at } = version;
  return (
    <Alert>
      <Scale />
      <AlertTitle>{t("activeTitle", { number: version.number })}</AlertTitle>
      <AlertDescription>
        {name && at ? t("activeApproved", { name, at: formatDateTime(at) }) : t("activeOriginal")}
      </AlertDescription>
    </Alert>
  );
}

/** Saving is confirmed by the draft panel itself, and dialogs show their own errors. */
function ActionFeedback({ actions, isDialogOpen }: { actions: PolicyActions; isDialogOpen: boolean }) {
  const t = useTranslations("accessPolicy");
  const { success, failure } = actions;
  if (failure && !isDialogOpen) return <ErrorAlert title={t("actionFailed")} error={failure.error} />;
  if (!success || success.action === "save") return null;
  return (
    <Alert variant="success">
      <CircleCheck />
      <AlertTitle>{t(`done.${success.action}`, { number: success.version.number })}</AlertTitle>
    </Alert>
  );
}

function ItemDialog({ dialog, ...props }: RuleDialogProps & { dialog: OpenDialog }) {
  if (dialog.list === "sod_rules") return <SodRuleDialog rule={dialog.item} {...props} />;
  if (dialog.list === "role_baselines") return <RoleBaselineDialog baseline={dialog.item} {...props} />;
  return <HighRiskDialog {...props} />;
}

function RulesNotice({ open, isEditor }: { open: PolicyVersion | null; isEditor: boolean }) {
  const t = useTranslations("accessPolicy");
  if (!isEditor) {
    return (
      <Alert>
        <Lock />
        <AlertTitle>{t("readOnlyTitle")}</AlertTitle>
        <AlertDescription>{t("readOnlyDescription")}</AlertDescription>
      </Alert>
    );
  }
  if (!open) return null;
  return (
    <p className="text-sm text-muted-foreground">
      {open.status === "DRAFT" ? t("showingDraft", { number: open.number }) : t("showingPending", { number: open.number })}
    </p>
  );
}

function PolicyWorkspace({ overview }: { overview: PolicyOverview }) {
  const t = useTranslations("accessPolicy");
  const session = useSession();
  const actions = usePolicyActions();
  const [tab, setTab] = useState<Tab>("rules");
  const [dialog, setDialog] = useState<OpenDialog | null>(null);

  const { active, open } = overview;
  // Only a convenience: the API checks the role and the second person again.
  const isEditor = session?.role === "IT_ADMIN";
  const canEdit = isEditor && open?.status !== "PENDING_APPROVAL";
  // A read-only person sees the rules in force; an editor sees the text being edited.
  const shown = isEditor && open ? open : active;
  const base: EditBase = { policy: shown.policy, revision: open?.revision ?? null };

  const saveDraft = (policy: AccessPolicy, revision: number | null, onSuccess?: () => void) =>
    actions.perform({ action: "save", run: () => api.savePolicyDraft(policy, revision) }, onSuccess);
  const restore = (number: number) =>
    actions.perform({ action: "restore", run: () => api.restorePolicyVersion(number) }, () => setTab("rules"));
  const openDialog = (next: PolicyDialog) => {
    actions.clear();
    setDialog({ ...next, base });
  };

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <ActiveVersionAlert version={active} />
      <ActionFeedback actions={actions} isDialogOpen={dialog !== null} />
      {open && (
        <OpenVersionPanel version={open} isEditor={isEditor} canReview={overview.can_review} actions={actions} />
      )}
      <Tabs value={tab} onValueChange={(value) => setTab(TABS.find((name) => name === value) ?? "rules")} className="gap-6">
        <TabsList>
          {TABS.map((name) => (
            <TabsTrigger key={name} value={name}>
              {t(`tabs.${name}`)}
            </TabsTrigger>
          ))}
        </TabsList>
        <TabsContent value="rules" className="flex min-w-0 flex-col gap-6">
          <RulesNotice open={open} isEditor={isEditor} />
          <PolicyRules
            policy={shown.policy}
            active={active.policy}
            editing={
              canEdit
                ? {
                    isBusy: actions.runningAction !== undefined,
                    onOpenDialog: openDialog,
                    onChange: (policy) => saveDraft(policy, base.revision),
                  }
                : undefined
            }
          />
        </TabsContent>
        <TabsContent value="history" className="min-w-0">
          <VersionHistory
            active={active}
            canRestore={isEditor && !open}
            isRestoring={actions.runningAction === "restore"}
            onRestore={restore}
          />
        </TabsContent>
      </Tabs>
      {dialog && (
        <ItemDialog
          dialog={dialog}
          policy={dialog.base.policy}
          isSaving={actions.runningAction === "save"}
          error={actions.failure?.error}
          onClose={() => setDialog(null)}
          onSave={(policy) => saveDraft(policy, dialog.base.revision, () => setDialog(null))}
        />
      )}
    </div>
  );
}
