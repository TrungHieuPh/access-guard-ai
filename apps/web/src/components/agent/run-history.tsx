"use client";

import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";

import { EngineBadge, RunOutcomes } from "@/components/agent/run-badges";
import { RunResult } from "@/components/agent/run-result";
import { columnHelper, DataTable } from "@/components/data-table";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { api } from "@/lib/api";
import type { AgentRun } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";
import { usePagedList } from "@/lib/use-paged-list";

const col = columnHelper<AgentRun>();

function useRunColumns(onSelect: (run: AgentRun) => void) {
  const t = useTranslations("agentRun");
  const formatDateTime = useFormatDateTime();
  return useMemo(
    () =>
      col.columns([
        col.accessor("id", {
          header: t("columns.id"),
          cell: (info) => (
            <Button
              variant="link"
              className="h-auto p-0 font-mono"
              aria-label={t("viewDetail", { id: info.getValue() })}
              onClick={() => onSelect(info.row.original)}
            >
              {info.getValue()}
            </Button>
          ),
        }),
        col.accessor("message", {
          header: t("columns.message"),
          cell: (info) => <span className="line-clamp-2 min-w-48 max-w-md whitespace-normal">{info.getValue()}</span>,
        }),
        col.display({
          id: "outcome",
          header: t("columns.outcome"),
          cell: (info) => <RunOutcomes run={info.row.original} />,
        }),
        col.accessor("engine", { header: t("columns.engine"), cell: (info) => <EngineBadge engine={info.getValue()} /> }),
        col.accessor("created_by", { header: t("columns.createdBy") }),
        col.accessor("created_at", {
          header: t("columns.createdAt"),
          cell: (info) => <span className="tabular-nums">{formatDateTime(info.getValue())}</span>,
        }),
      ]),
    [t, formatDateTime, onSelect],
  );
}

/** Runs the signed-in person may see: their own, or everyone's for IT Admin (decided by the API). */
export function RunHistory() {
  const t = useTranslations("agentRun");
  const [selectedRun, setSelectedRun] = useState<AgentRun | null>(null);
  const columns = useRunColumns(setSelectedRun);
  const list = usePagedList({ queryKey: "agent-runs", fetchPage: api.listAgentRuns });

  return (
    <>
      <DataTable
        columns={columns}
        list={list}
        searchPlaceholder={t("search")}
        empty={{ title: t("emptyTitle"), description: t("emptyDescription") }}
      />
      <Sheet open={selectedRun !== null} onOpenChange={(isOpen) => !isOpen && setSelectedRun(null)}>
        <SheetContent className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-2xl">
          {selectedRun && (
            <>
              <SheetHeader>
                <SheetTitle className="font-mono">{selectedRun.id}</SheetTitle>
                <SheetDescription>{selectedRun.message}</SheetDescription>
              </SheetHeader>
              <div className="px-6 pb-6">
                <RunResult run={selectedRun} onRunChange={setSelectedRun} />
              </div>
            </>
          )}
        </SheetContent>
      </Sheet>
    </>
  );
}
