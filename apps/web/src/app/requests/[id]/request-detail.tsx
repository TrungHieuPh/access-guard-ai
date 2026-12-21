"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ChevronRight, FlaskConical } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";
import type { ComponentProps } from "react";

import { AiExplanationCard } from "@/components/dry-run/ai-explanation";
import { BlastRadiusCard } from "@/components/dry-run/blast-radius";
import { DiffSummary, DiffTable } from "@/components/dry-run/diff-table";
import { SodAlert } from "@/components/dry-run/sod-alert";
import { ErrorAlert, QueryState } from "@/components/query-state";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyScreen } from "@/components/empty-screen";
import { api } from "@/lib/api";
import { formatJobRole } from "@/lib/labels";
import { useSession } from "@/lib/session";
import type { AccessRequest, DryRunResult, RequestStatus } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";

import { ActionBar, type RequestAction } from "./action-bar";

const ACTION_CALLS: Record<RequestAction, (id: string) => Promise<AccessRequest>> = {
  dryRun: api.runDryRun,
  submit: api.submitForApproval,
  approve: api.approve,
  reject: api.reject,
  rollback: api.rollback,
};

const QUERY_KEYS_TO_REFRESH = ["requests", "audit-logs", "alerts"];

const WORKFLOW_STEPS: RequestStatus[] = ["DRAFT", "DRY_RUN", "PENDING_HITL", "EXECUTED"];

type BadgeVariant = ComponentProps<typeof Badge>["variant"];

function stepVariant(stepIndex: number, currentIndex: number): BadgeVariant {
  if (stepIndex === currentIndex) return "default";
  return stepIndex < currentIndex ? "secondary" : "outline";
}

export function RequestDetail() {
  const t = useTranslations("requestDetail");
  const { id } = useParams<{ id: string }>();
  const session = useSession();
  const queryClient = useQueryClient();
  const { data: request, isPending, error } = useQuery({
    queryKey: ["request", id],
    queryFn: () => api.getRequest(id),
  });

  const mutation = useMutation({
    mutationFn: (action: RequestAction) => ACTION_CALLS[action](id),
    onSuccess: (updated) => {
      queryClient.setQueryData(["request", id], updated);
    },
    onSettled: () => {
      // A blocked execute also writes an audit entry, so refresh on failure too.
      for (const key of QUERY_KEYS_TO_REFRESH) queryClient.invalidateQueries({ queryKey: [key] });
    },
  });

  return (
    <>
      <Button variant="ghost" size="sm" className="self-start" asChild>
        <Link href="/requests">
          <ArrowLeft data-icon="inline-start" />
          {t("backToList")}
        </Link>
      </Button>

      {!request && <QueryState isPending={isPending} error={error} />}

      {request && (
        <>
          <RequestSummary request={request} />
          <ActionBar
            request={request}
            isAdmin={session?.role === "IT_ADMIN"}
            hasSession={session !== null}
            pendingAction={mutation.isPending ? mutation.variables : undefined}
            onAction={mutation.mutate}
          />
          {mutation.error && <ErrorAlert title={t("actionFailed")} error={mutation.error} />}
          {request.dry_run ? <DryRunReport dryRun={request.dry_run} /> : <DryRunEmpty />}
        </>
      )}
    </>
  );
}

function SummaryRow({ term, children }: { term: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{term}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

function RequestSummary({ request }: { request: AccessRequest }) {
  const t = useTranslations("requestDetail");
  const typeLabel = useTranslations("requestType");
  const formatDateTime = useFormatDateTime();
  const currentIndex = WORKFLOW_STEPS.indexOf(request.status);
  const isOnMainPath = currentIndex >= 0;

  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-lg font-semibold">{request.id}</h1>
        <Badge variant="outline">{typeLabel(request.type)}</Badge>
        <StatusBadge status={request.status} />
      </div>

      <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2 lg:grid-cols-4">
        <SummaryRow term={t("employee")}>
          <span className="font-medium">{request.employee.full_name}</span>
          <span className="block text-muted-foreground">{request.employee.email}</span>
        </SummaryRow>
        <SummaryRow term={t("currentRole")}>{formatJobRole(request.from_role)}</SummaryRow>
        <SummaryRow term={t("newRole")}>
          {formatJobRole(request.to_role)}
          {request.handover_keep_old_access && <span className="block text-muted-foreground">{t("keepOldAccess")}</span>}
        </SummaryRow>
        <SummaryRow term={t("createdBy")}>
          {request.created_by}
          <span className="block text-muted-foreground tabular-nums">{formatDateTime(request.created_at)}</span>
        </SummaryRow>
        {request.reason && <SummaryRow term={t("reason")}>{request.reason}</SummaryRow>}
      </dl>

      {isOnMainPath && (
        <ol className="flex flex-wrap items-center gap-1" aria-label={t("progress")}>
          {WORKFLOW_STEPS.map((step, index) => (
            <li key={step} className="flex items-center gap-1" aria-current={index === currentIndex ? "step" : undefined}>
              {index > 0 && <ChevronRight className="size-3.5 text-muted-foreground" aria-hidden />}
              <Badge variant={stepVariant(index, currentIndex)}>{step}</Badge>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function DryRunReport({ dryRun }: { dryRun: DryRunResult }) {
  const t = useTranslations("requestDetail");
  const formatDateTime = useFormatDateTime();
  return (
    <>
      <SodAlert violations={dryRun.sod_violations} />
      <div className="grid gap-4 xl:grid-cols-5">
        <Card className="xl:col-span-3">
          <CardHeader>
            <CardTitle>{t("diffTitle")}</CardTitle>
            <CardDescription>{t("diffDescription", { at: formatDateTime(dryRun.generated_at) })}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <DiffSummary diff={dryRun.diff} />
            <DiffTable diff={dryRun.diff} />
          </CardContent>
        </Card>
        <div className="flex flex-col gap-4 xl:col-span-2">
          <AiExplanationCard explanation={dryRun.ai_explanation} />
          <BlastRadiusCard items={dryRun.blast_radius} />
        </div>
      </div>
    </>
  );
}

function DryRunEmpty() {
  const t = useTranslations("requestDetail");
  return <EmptyScreen icon={FlaskConical} title={t("dryRunEmptyTitle")} description={t("dryRunEmptyDescription")} />;
}
