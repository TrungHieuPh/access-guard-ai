"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, CircleHelp, OctagonAlert, Plus, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { EngineBadge, OutcomeBadge } from "@/components/agent/run-badges";
import { RunSteps } from "@/components/agent/run-steps";
import { DiffSummary, DiffTable } from "@/components/dry-run/diff-table";
import { SodAlert } from "@/components/dry-run/sod-alert";
import { ErrorAlert } from "@/components/query-state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import { formatJobRole } from "@/lib/labels";
import type { AgentClarification, AgentRun, CreateRequestInput } from "@/lib/types";

const MS_PER_SECOND = 1000;

function Fact({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{term}</dt>
      <dd className="text-sm">{children}</dd>
    </div>
  );
}

function RunFacts({ run }: { run: AgentRun }) {
  const t = useTranslations("agentRun");
  if (!run.employee) return null;
  return (
    <dl className="grid gap-x-8 gap-y-3 sm:grid-cols-2">
      <Fact term={t("employee")}>
        <span className="font-medium">{run.employee.full_name}</span>
      </Fact>
      <Fact term={t("currentRole")}>{formatJobRole(run.employee)}</Fact>
      {run.proposal?.to_role && <Fact term={t("newRole")}>{formatJobRole(run.proposal.to_role)}</Fact>}
      {run.proposal?.reason && <Fact term={t("reason")}>{run.proposal.reason}</Fact>}
      {run.rationale && <Fact term={t("rationale")}>{run.rationale}</Fact>}
    </dl>
  );
}

function ClarificationNotice({ clarification }: { clarification: AgentClarification }) {
  const t = useTranslations("agentRun");
  const { code, question, candidates } = clarification;
  return (
    <Alert variant="warning">
      <CircleHelp />
      <AlertTitle>{t("clarificationTitle")}</AlertTitle>
      <AlertDescription>
        <p>{code === "QUESTION" ? question : t(`clarification.${code}`)}</p>
        {candidates.length > 0 && (
          <ul className="mt-2 flex flex-wrap gap-2">
            {candidates.map((candidate) => (
              <li key={candidate}>
                <Badge variant="outline">{candidate}</Badge>
              </li>
            ))}
          </ul>
        )}
      </AlertDescription>
    </Alert>
  );
}

function RunNotices({ run }: { run: AgentRun }) {
  const t = useTranslations("agentRun");
  return (
    <>
      {run.is_fallback && <p className="text-sm text-muted-foreground">{t("fallback")}</p>}
      {run.clarification && <ClarificationNotice clarification={run.clarification} />}
      {run.avoided_rule_ids.length > 0 && (
        <Alert>
          <ShieldCheck />
          <AlertTitle>{t("avoidedTitle")}</AlertTitle>
          <AlertDescription>{t("avoidedDescription", { rules: run.avoided_rule_ids.join(", ") })}</AlertDescription>
        </Alert>
      )}
      {run.outcome === "BLOCKED" && (
        <p className="flex items-center gap-2 text-sm text-destructive">
          <OctagonAlert className="size-4 shrink-0" aria-hidden />
          {t("blockedDescription")}
        </p>
      )}
    </>
  );
}

function CreateDraftButton({ proposal }: { proposal: CreateRequestInput }) {
  const t = useTranslations("agentRun");
  const router = useRouter();
  const queryClient = useQueryClient();
  const create = useMutation({
    mutationFn: () => api.createRequest(proposal),
    onSuccess: (request) => {
      queryClient.invalidateQueries({ queryKey: ["requests"] });
      router.push(`/requests/${request.id}`);
    },
  });

  return (
    <div className="flex flex-col items-start gap-3">
      <Button disabled={create.isPending} onClick={() => create.mutate()}>
        {create.isPending ? <Spinner data-icon="inline-start" /> : <Plus data-icon="inline-start" />}
        {t("createDraft")}
      </Button>
      {create.error && <ErrorAlert title={t("createDraftFailed")} error={create.error} />}
    </div>
  );
}

function RunNextStep({ run }: { run: AgentRun }) {
  const t = useTranslations("agentRun");
  if (run.request_id) {
    return (
      <Button className="self-start" asChild>
        <Link href={`/requests/${run.request_id}`}>
          {t("openDraft", { id: run.request_id })}
          <ArrowRight data-icon="inline-end" />
        </Link>
      </Button>
    );
  }
  if (run.outcome === "PROPOSED" && run.proposal) return <CreateDraftButton proposal={run.proposal} />;
  return null;
}

/** One agent run: what it concluded, the proof from the rules, and the steps behind it. */
export function RunResult({ run }: { run: AgentRun }) {
  const t = useTranslations("agentRun");
  const typeLabel = useTranslations("requestType");
  const summary =
    run.proposal && run.employee
      ? t("summary", { type: typeLabel(run.proposal.type), name: run.employee.full_name })
      : run.message;

  return (
    <article className="flex min-w-0 flex-col gap-5" aria-label={run.id}>
      <header className="flex flex-col gap-2">
        <h2 className="font-heading text-lg font-semibold break-words">{summary}</h2>
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <OutcomeBadge outcome={run.outcome} />
          <EngineBadge engine={run.engine} />
          <span className="font-mono">{run.id}</span>
          <span className="tabular-nums">{t("duration", { seconds: (run.elapsed_ms / MS_PER_SECOND).toFixed(1) })}</span>
        </div>
      </header>
      <RunNotices run={run} />
      <RunFacts run={run} />
      <RunNextStep run={run} />
      {run.simulation && (
        <>
          <SodAlert violations={run.simulation.sod_violations} />
          <DiffSummary diff={run.simulation.diff} />
          <DiffTable diff={run.simulation.diff} />
        </>
      )}
      <RunSteps steps={run.steps} />
    </article>
  );
}
