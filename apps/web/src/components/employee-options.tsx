"use client";

import { Check } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState, type KeyboardEvent } from "react";

import { ErrorAlert, LoadingRows } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatJobRole } from "@/lib/labels";
import type { Employee } from "@/lib/types";
import { usePagedList } from "@/lib/use-paged-list";
import { cn } from "@/lib/utils";

const VISIBLE_MATCHES = 8;
const LOADING_ROWS = 3;

/** Everything needed to tell namesakes apart. */
export function EmployeeSummaryText({ employee }: { employee: Employee }) {
  const t = useTranslations("requestForm");
  return (
    <span className="flex min-w-0 flex-col gap-0.5 text-left">
      <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
        <span className="font-medium">{employee.full_name}</span>
        <span className="text-muted-foreground">{employee.id}</span>
        {employee.status === "TERMINATED" && <Badge variant="warning">{t("terminated")}</Badge>}
      </span>
      <span className="text-xs font-normal break-words text-muted-foreground">
        {t("employeeDetail", { role: formatJobRole(employee), email: employee.email })}
      </span>
    </span>
  );
}

/** Search as you type over any number of employees: the API searches, only the first matches are loaded. */
export function useEmployeeOptions(onSelect: (employee: Employee) => void) {
  const listId = useId();
  const [activeIndex, setActiveIndex] = useState(0);
  const list = usePagedList({ queryKey: "employees", fetchPage: api.listEmployees, pageSize: VISIBLE_MATCHES });
  const matches = list.page?.items ?? [];
  const active = matches[Math.min(activeIndex, matches.length - 1)];
  const optionId = (employee: Employee) => `${listId}-${employee.id}`;

  /** Returns whether the key was used to move in the list or to pick from it. */
  const handleKeyDown = (event: KeyboardEvent): boolean => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (!step && event.key !== "Enter") return false;
    event.preventDefault();
    if (step) setActiveIndex(Math.min(Math.max(activeIndex + step, 0), Math.max(matches.length - 1, 0)));
    // Not while the rows still belong to the previous search: Enter must never pick someone unseen.
    else if (active && !list.isRefreshing) onSelect(active);
    return true;
  };

  return {
    list,
    listId,
    matches,
    active,
    optionId,
    onSelect,
    handleKeyDown,
    activeOptionId: active && optionId(active),
    search: (text: string) => {
      list.setSearchText(text);
      setActiveIndex(0);
    },
  };
}

export type EmployeeOptionsState = ReturnType<typeof useEmployeeOptions>;

export function EmployeeOptions({ options, selectedId }: { options: EmployeeOptionsState; selectedId?: string }) {
  const t = useTranslations("requestForm");
  const { list, listId, matches, active, optionId, onSelect } = options;
  const hiddenCount = (list.page?.total ?? 0) - matches.length;

  return (
    <>
      {list.isPending && <LoadingRows rows={LOADING_ROWS} />}
      {list.error && <ErrorAlert error={list.error} />}
      <div id={listId} role="listbox" aria-label={t("employee")} aria-busy={list.isRefreshing} className="flex flex-col aria-busy:opacity-60">
        {matches.map((employee) => (
          <Button
            key={employee.id}
            id={optionId(employee)}
            type="button"
            role="option"
            variant="ghost"
            tabIndex={-1}
            aria-selected={employee.id === selectedId}
            // Keeps the focus where the person is typing.
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => onSelect(employee)}
            className={cn(
              "h-auto min-h-9 justify-between px-3 py-1.5 font-normal whitespace-normal text-foreground",
              employee === active && "bg-muted",
            )}
          >
            <EmployeeSummaryText employee={employee} />
            {employee.id === selectedId && <Check aria-hidden />}
          </Button>
        ))}
      </div>
      {list.page?.total === 0 && <p className="px-3 py-2 text-muted-foreground">{t("employeeNoMatch")}</p>}
      {hiddenCount > 0 && <p className="px-3 text-xs text-muted-foreground">{t("employeeMoreMatches", { count: hiddenCount })}</p>}
    </>
  );
}
