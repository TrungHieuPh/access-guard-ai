"use client";

import { ArrowRight, OctagonAlert, Plus, Send, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import { ActionButton } from "@/components/action-button";
import { OutcomeBadge } from "@/components/agent/run-badges";
import { RunItemFix } from "@/components/agent/run-item-fix";
import { useRunItemActions, type RunRow } from "@/components/agent/use-run-item-actions";
import { DiffSummary, DiffTable } from "@/components/dry-run/diff-table";
import { SodAlert } from "@/components/dry-run/sod-alert";
import { ErrorAlert } from "@/components/query-state";
import { StatusBadge } from "@/components/status-badge";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { formatJobRole } from "@/lib/labels";
import type { AgentRun, AgentRunItem, ResolveRunItemInput } from "@/lib/types";

const DETAILS = "details";

function Person({ item: { employee, mention } }: { item: AgentRunItem }) {
  const t = useTranslations("agentRun");
  if (!employee) return <p className="font-medium break-words">{mention}</p>;
  // Shown when the message wrote the person differently, so that a wrong match is noticed.
  const isWrittenDifferently = !mention.includes(employee.id) && mention.toLowerCase() !== employee.full_name.toLowerCase();
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <p className="break-words">
        <span className="font-medium">{employee.full_name}</span> <span className="text-muted-foreground">{employee.id}</span>
      </p>
      <p className="text-xs break-words text-muted-foreground">{employee.email}</p>
      {isWrittenDifferently && <p className="text-xs break-words text-muted-foreground">{t("mentionedAs", { mention })}</p>}
    </div>
  );
}

function RoleChange({ item }: { item: AgentRunItem }) {
  const t = useTranslations("agentRun");
  const { request_type, employee, to_role } = item;
  if (request_type === "OFFBOARDING") return <p className="text-muted-foreground">{t("revokeAll")}</p>;
  if (!to_role) return null;
  return (
    <p className="flex flex-wrap items-center gap-x-1.5 text-muted-foreground">
      {employee && request_type === "INTERNAL_TRANSFER" && (
        <>
          {formatJobRole(employee)}
          <ArrowRight className="size-3.5" aria-label={t("roleChangeArrow")} />
        </>
      )}
      <span className="text-foreground">{formatJobRole(to_role)}</span>
    </p>
  );
}

function Change({ item }: { item: AgentRunItem }) {
  const t = useTranslations("agentRun");
  const typeLabel = useTranslations("requestType");
  if (item.outcome === "NO_CHANGE") return <p className="text-muted-foreground">{t("noChange")}</p>;
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      {item.request_type && <p className="font-medium">{typeLabel(item.request_type)}</p>}
      <RoleChange item={item} />
      {item.handover_keep_old_access && <p className="text-xs text-muted-foreground">{t("keepsOldAccess")}</p>}
    </div>
  );
}

function Result({ row: { item, requestId, request } }: { row: RunRow }) {
  const t = useTranslations("agentRun");
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 sm:flex-col sm:items-end">
      {request && request.status !== "DRAFT" ? <StatusBadge status={request.status} /> : <OutcomeBadge outcome={item.outcome} />}
      {requestId && (
        <Button variant="link" className="h-auto p-0" asChild>
          <Link href={`/requests/${requestId}`}>{t("openRequest", { id: requestId })}</Link>
        </Button>
      )}
    </div>
  );
}

function Notices({ row: { item, error } }: { row: RunRow }) {
  const t = useTranslations("agentRun");
  return (
    <>
      {item.avoided_rule_ids.length > 0 && (
        <p className="flex items-start gap-2 text-sm">
          <ShieldCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
          <span>{t("avoidedDescription", { rules: item.avoided_rule_ids.join(", ") })}</span>
        </p>
      )}
      {item.outcome === "BLOCKED" && (
        <p className="flex items-start gap-2 text-sm text-destructive">
          <OctagonAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
          <span>{t("blockedDescription")}</span>
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </>
  );
}

function Fact({ term, children }: { term: string; children: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-xs text-muted-foreground">{term}</dt>
      <dd className="break-words">{children}</dd>
    </div>
  );
}

function Details({ item, isOpenAtFirst }: { item: AgentRunItem; isOpenAtFirst: boolean }) {
  const t = useTranslations("agentRun");
  const { simulation, reason, rationale } = item;
  if (!simulation) return null;
  return (
    <Accordion type="multiple" defaultValue={isOpenAtFirst ? [DETAILS] : []}>
      <AccordionItem value={DETAILS}>
        <AccordionTrigger className="py-1.5 text-primary">{t("details")}</AccordionTrigger>
        <AccordionContent className="flex flex-col gap-5 pt-2 text-foreground">
          <SodAlert violations={simulation.sod_violations} />
          <DiffSummary diff={simulation.diff} />
          <DiffTable diff={simulation.diff} />
          {(rationale || reason) && (
            <dl className="flex flex-col gap-3">
              {rationale && <Fact term={t("rationale")}>{rationale}</Fact>}
              {reason && <Fact term={t("reason")}>{reason}</Fact>}
            </dl>
          )}
        </AccordionContent>
      </AccordionItem>
    </Accordion>
  );
}

interface RunItemRowProps {
  row: RunRow;
  isOnlyRow: boolean;
  isBusy: boolean;
  onResolve: (answer: ResolveRunItemInput) => void;
}

function RunItemRow({ row, isOnlyRow, isBusy, onResolve }: RunItemRowProps) {
  const { item } = row;
  return (
    <li className="flex flex-col gap-3 border-t py-4 first:border-t-0 first:pt-0 last:pb-0">
      <div className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[minmax(0,5fr)_minmax(0,6fr)_auto]">
        <Person item={item} />
        <Change item={item} />
        <Result row={row} />
      </div>
      <Notices row={row} />
      <RunItemFix item={item} isDisabled={isBusy} onResolve={onResolve} />
      <Details item={item} isOpenAtFirst={isOnlyRow} />
    </li>
  );
}

type RunItemActions = ReturnType<typeof useRunItemActions>;

/** One click for everyone who is ready. People who still need an answer stay in the table and do not hold it up. */
function BatchActions({ actions, waitingCount }: { actions: RunItemActions; waitingCount: number }) {
  const t = useTranslations("agentRun");
  const { proposed, submittable, submit, createDrafts, isBusy } = actions;
  const submittedCount = submit.data?.filter(({ is_successful }) => is_successful).length ?? 0;
  return (
    <div className="flex flex-col gap-3 border-t pt-4 empty:hidden">
      {(proposed.length > 0 || submittable.length > 0) && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          {proposed.length > 0 && (
            <ActionButton
              icon={Plus}
              label={t("createDrafts", { count: proposed.length })}
              isRunning={createDrafts.isPending}
              isDisabled={isBusy}
              onRun={() => createDrafts.mutate()}
            />
          )}
          {submittable.length > 0 && (
            <ActionButton
              icon={Send}
              label={t("submitRequests", { count: submittable.length })}
              isRunning={submit.isPending}
              isDisabled={isBusy}
              onRun={() => submit.mutate()}
            />
          )}
          {waitingCount > 0 && <p className="text-sm text-muted-foreground">{t("waitingRows", { count: waitingCount })}</p>}
        </div>
      )}
      {submit.error && <ErrorAlert title={t("submitFailed")} error={submit.error} />}
      {submittedCount > 0 && (
        <p role="status" className="text-sm text-success">
          {t("submitted", { count: submittedCount })}
        </p>
      )}
    </div>
  );
}

/** One row per person of the message. Mount it per run (`key`), since it remembers what was done here. */
export function RunItems({ run, onRunChange }: { run: AgentRun; onRunChange: (run: AgentRun) => void }) {
  const t = useTranslations("agentRun");
  const actions = useRunItemActions(run, onRunChange);
  const { rows, isBusy, resolve } = actions;
  const waitingCount = run.items.filter(({ outcome }) => outcome === "NEEDS_CLARIFICATION").length;

  return (
    <section className="flex min-w-0 flex-col gap-4 rounded-md border p-4">
      <ul aria-label={t("people")} className="flex flex-col">
        {rows.map((row) => (
          <RunItemRow
            key={row.item.position}
            row={row}
            isOnlyRow={rows.length === 1}
            isBusy={isBusy}
            onResolve={(answer) => resolve.mutate({ position: row.item.position, answer })}
          />
        ))}
      </ul>
      <BatchActions actions={actions} waitingCount={waitingCount} />
    </section>
  );
}
