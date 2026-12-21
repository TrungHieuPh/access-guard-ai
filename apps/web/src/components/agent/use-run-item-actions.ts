import { useMutation, useQueries, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, errorMessage } from "@/lib/api";
import type { AccessRequest, AgentRun, AgentRunItem, ResolveRunItemInput } from "@/lib/types";

const QUERY_KEYS_TO_REFRESH = ["agent-runs", "requests", "request", "audit-logs"];

type ErrorByPosition = Record<number, string>;

/** A run item together with the request that came out of it, as it stands now. */
export interface RunRow {
  item: AgentRunItem;
  requestId: string | null;
  request: AccessRequest | undefined;
  error: string | undefined;
}

function canSubmit({ request }: RunRow): boolean {
  if (request?.status === "DRAFT") return true;
  const hasCriticalConflict = request?.dry_run?.sod_violations.some(({ severity }) => severity === "CRITICAL") ?? false;
  return request?.status === "DRY_RUN" && !hasCriticalConflict;
}

async function createDraft({ request_type, employee, to_role, handover_keep_old_access, reason }: AgentRunItem) {
  if (!request_type || !employee) throw new Error("Only an item with a person and a request type can be proposed");
  return api.createRequest({ type: request_type, employee_id: employee.id, to_role, handover_keep_old_access, reason });
}

/** Everything that can be done with the people of one run. Mount it per run: drafts created here are kept locally. */
export function useRunItemActions(run: AgentRun, onRunChange: (run: AgentRun) => void) {
  const queryClient = useQueryClient();
  const [createdIds, setCreatedIds] = useState<Record<number, string>>({});
  const [errors, setErrors] = useState<ErrorByPosition>({});
  const refresh = () => {
    for (const key of QUERY_KEYS_TO_REFRESH) queryClient.invalidateQueries({ queryKey: [key] });
  };

  const requestIdOf = (item: AgentRunItem) => item.request_id ?? createdIds[item.position] ?? null;
  const requestIds = run.items.map(requestIdOf).filter((id) => id !== null);
  const requests = useQueries({
    queries: requestIds.map((id) => ({ queryKey: ["request", id], queryFn: () => api.getRequest(id) })),
  });
  const rows: RunRow[] = run.items.map((item) => {
    const requestId = requestIdOf(item);
    const request = requestId === null ? undefined : requests[requestIds.indexOf(requestId)]?.data;
    return { item, requestId, request, error: errors[item.position] };
  });
  const submittable = rows.filter(canSubmit);
  const proposed = rows.filter(({ item, requestId }) => item.outcome === "PROPOSED" && requestId === null);

  const resolve = useMutation({
    mutationFn: ({ position, answer }: { position: number; answer: ResolveRunItemInput }) =>
      api.resolveRunItem(run.id, position, answer),
    onMutate: () => setErrors({}),
    onSuccess: onRunChange,
    onError: (error, { position }) => setErrors({ [position]: errorMessage(error) }),
    onSettled: refresh,
  });

  const submit = useMutation({
    mutationFn: () => api.submitRequests(submittable.map(({ requestId }) => requestId).filter((id) => id !== null)),
    onMutate: () => setErrors({}),
    onSuccess: (results) => {
      const failed = results.filter(({ is_successful }) => !is_successful);
      const findPosition = (id: string) => rows.find(({ requestId }) => requestId === id)?.item.position ?? 0;
      setErrors(Object.fromEntries(failed.map(({ request_id, error }) => [findPosition(request_id), error ?? ""])));
    },
    onSettled: refresh,
  });

  const createDrafts = useMutation({
    mutationFn: async () => {
      setErrors({});
      // One after the other, and kept as soon as it exists: a failure must not lead to creating it twice.
      for (const { item } of proposed) {
        try {
          const { id } = await createDraft(item);
          setCreatedIds((current) => ({ ...current, [item.position]: id }));
        } catch (error) {
          setErrors((current) => ({ ...current, [item.position]: errorMessage(error) }));
        }
      }
    },
    onSettled: refresh,
  });

  return {
    rows,
    submittable,
    proposed,
    resolve,
    submit,
    createDrafts,
    // One action at a time: two answers to the same run would overwrite each other.
    isBusy: resolve.isPending || submit.isPending || createDrafts.isPending,
  };
}
