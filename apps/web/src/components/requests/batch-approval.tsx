"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, CircleAlert } from "lucide-react";
import { useTranslations } from "next-intl";
import { createContext, useContext, useState, type ReactNode } from "react";

import { ConfirmedActionButton } from "@/components/action-button";
import { ErrorAlert } from "@/components/query-state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { api } from "@/lib/api";
import type { AccessRequest } from "@/lib/types";

const QUERY_KEYS_TO_REFRESH = ["requests", "request", "alerts", "audit-logs"];

export const hasSodConflict = (request: AccessRequest) => (request.dry_run?.sod_violations.length ?? 0) > 0;

/** The API enforces the same rule: anyone with a SoD conflict is reviewed on their own. */
const canApproveTogether = (request: AccessRequest) =>
  request.status === "PENDING_HITL" && request.dry_run !== null && !hasSodConflict(request);

interface Selection {
  /** By request ID. Rows picked on other pages or in earlier searches stay picked. */
  selected: Map<string, AccessRequest>;
  /** Rows of the page on screen that may be approved together. */
  selectable: AccessRequest[];
  isLocked: boolean;
  setSelected: (requests: AccessRequest[], isSelected: boolean) => void;
}

// A context, not table columns: new column definitions would remount the checkboxes and drop the keyboard focus.
const SelectionContext = createContext<Selection | null>(null);

function useSelection(): Selection {
  const selection = useContext(SelectionContext);
  if (!selection) throw new Error("The selection checkboxes need a <BatchApproval> around them");
  return selection;
}

export function SelectRequest({ request }: { request: AccessRequest }) {
  const t = useTranslations("requests.batch");
  const { selected, isLocked, setSelected } = useSelection();
  if (!canApproveTogether(request)) return null;
  return (
    <Checkbox
      aria-label={t("select", { id: request.id, name: request.employee.full_name })}
      checked={selected.has(request.id)}
      disabled={isLocked}
      onCheckedChange={(isChecked) => setSelected([request], isChecked === true)}
    />
  );
}

export function SelectPage() {
  const t = useTranslations("requests.batch");
  const { selected, selectable, isLocked, setSelected } = useSelection();
  const isEveryRowSelected = selectable.length > 0 && selectable.every(({ id }) => selected.has(id));
  return (
    <Checkbox
      aria-label={t("selectPage")}
      checked={isEveryRowSelected}
      disabled={isLocked || selectable.length === 0}
      onCheckedChange={(isChecked) => setSelected(selectable, isChecked === true)}
    />
  );
}

function useApproveSelected(onDone: () => void) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (requests: AccessRequest[]) => {
      const results = await api.approveRequests(requests.map(({ id }) => id));
      const nameById = new Map(requests.map(({ id, employee }) => [id, employee.full_name]));
      return results.map((result) => ({ ...result, name: nameById.get(result.request_id) ?? "" }));
    },
    onSuccess: onDone,
    onSettled: () => {
      for (const key of QUERY_KEYS_TO_REFRESH) queryClient.invalidateQueries({ queryKey: [key] });
    },
  });
}

type ApprovalResult = NonNullable<ReturnType<typeof useApproveSelected>["data"]>[number];

function ApprovalResults({ results }: { results: ApprovalResult[] }) {
  const t = useTranslations("requests.batch");
  const failed = results.filter(({ is_successful }) => !is_successful);
  const approvedCount = results.length - failed.length;
  return (
    <>
      {approvedCount > 0 && (
        <p role="status" className="text-sm text-success">
          {t("approved", { count: approvedCount })}
        </p>
      )}
      {failed.length > 0 && (
        <Alert variant="destructive">
          <CircleAlert />
          <AlertTitle>{t("notApproved", { count: failed.length })}</AlertTitle>
          <AlertDescription>
            <ul>
              {failed.map(({ request_id, name, error }) => (
                <li key={request_id}>{t("notApprovedReason", { id: request_id, name, reason: error ?? "" })}</li>
              ))}
            </ul>
          </AlertDescription>
        </Alert>
      )}
    </>
  );
}

/** For IT Admin: approves the requests without any SoD conflict in one go. Every request keeps its own audit entry. */
export function BatchApproval({ pageRequests, children }: { pageRequests: AccessRequest[]; children: ReactNode }) {
  const t = useTranslations("requests.batch");
  const [selected, setSelectedMap] = useState<Map<string, AccessRequest>>(new Map());
  const approve = useApproveSelected(() => setSelectedMap(new Map()));
  const requests = [...selected.values()];

  const setSelected = (changed: AccessRequest[], isSelected: boolean) =>
    setSelectedMap((current) => {
      const next = new Map(current);
      for (const request of changed) {
        if (isSelected) next.set(request.id, request);
        else next.delete(request.id);
      }
      return next;
    });

  return (
    <SelectionContext
      value={{ selected, selectable: pageRequests.filter(canApproveTogether), isLocked: approve.isPending, setSelected }}
    >
      <div aria-live="polite" className="flex flex-col gap-3 empty:hidden">
        {requests.length > 0 && (
          <div className="flex flex-wrap items-center gap-3">
            <ConfirmedActionButton
              icon={Check}
              label={t("approve", { count: requests.length })}
              isRunning={approve.isPending}
              isDisabled={approve.isPending}
              confirmTitle={t("confirmTitle", { count: requests.length })}
              confirmDescription={t("confirmDescription", {
                names: requests.map(({ id, employee }) => `${employee.full_name} (${id})`).join(", "),
              })}
              onConfirm={() => approve.mutate(requests)}
            />
            <Button variant="outline" disabled={approve.isPending} onClick={() => setSelectedMap(new Map())}>
              {t("clear")}
            </Button>
          </div>
        )}
        {approve.error && <ErrorAlert title={t("failed")} error={approve.error} />}
        {approve.data && requests.length === 0 && <ApprovalResults results={approve.data} />}
      </div>
      {children}
    </SelectionContext>
  );
}
