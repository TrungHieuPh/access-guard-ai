"use client";

import { CircleHelp } from "lucide-react";
import { useTranslations } from "next-intl";

import { EngineBadge, RunOutcomes } from "@/components/agent/run-badges";
import { ClarificationText } from "@/components/agent/run-item-fix";
import { RunItems } from "@/components/agent/run-items";
import { RunSteps } from "@/components/agent/run-steps";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type { AgentRun } from "@/lib/types";

const MS_PER_SECOND = 1000;

function useRunSummary({ items, message }: AgentRun): string {
  const t = useTranslations("agentRun");
  const typeLabel = useTranslations("requestType");
  if (items.length > 1) return t("summaryPeople", { count: items.length });
  const item = items[0];
  if (!item?.request_type || !item.employee) return message;
  return t("summary", { type: typeLabel(item.request_type), name: item.employee.full_name });
}

/** One agent run: what became of every person in the message, the proof from the rules, and the steps behind it. */
export function RunResult({ run, onRunChange }: { run: AgentRun; onRunChange: (run: AgentRun) => void }) {
  const t = useTranslations("agentRun");
  const summary = useRunSummary(run);

  return (
    <article className="flex min-w-0 flex-col gap-5" aria-label={run.id}>
      <header className="flex flex-col gap-2">
        <h2 className="font-heading text-lg font-semibold break-words">{summary}</h2>
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          {/* A single row already shows its own outcome. */}
          {run.items.length !== 1 && <RunOutcomes run={run} />}
          <EngineBadge engine={run.engine} />
          <span className="font-mono">{run.id}</span>
          <span className="tabular-nums">{t("duration", { seconds: (run.elapsed_ms / MS_PER_SECOND).toFixed(1) })}</span>
        </div>
      </header>
      {run.is_fallback && <p className="text-sm text-muted-foreground">{t("fallback")}</p>}
      {run.clarification && (
        <Alert variant="warning">
          <CircleHelp />
          <AlertTitle>{t("clarificationTitle")}</AlertTitle>
          <AlertDescription>
            <ClarificationText clarification={run.clarification} />
          </AlertDescription>
        </Alert>
      )}
      {run.items.length > 0 && <RunItems key={run.id} run={run} onRunChange={onRunChange} />}
      <RunSteps run={run} />
    </article>
  );
}
