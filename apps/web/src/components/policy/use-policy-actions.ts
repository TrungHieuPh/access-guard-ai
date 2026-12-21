import { useMutation, useQueryClient } from "@tanstack/react-query";

import type { PolicyVersion } from "@/lib/types";

export type PolicyAction = "save" | "restore" | "submit" | "withdraw" | "discard" | "approve" | "reject";

interface PolicyCommand {
  action: PolicyAction;
  run: () => Promise<PolicyVersion>;
}

// New rules also change alerts, the roles people can request and what the agent reads.
const QUERY_KEYS_TO_REFRESH = [
  "policy-overview",
  "policy-versions",
  "policy-version",
  "policy-impact",
  "audit-logs",
  "alerts",
  "roles",
];

/** One change at a time: every write needs the revision that the previous one returned. */
export function usePolicyActions() {
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: ({ run }: PolicyCommand) => run(),
    // Also after a failure: a 409 means the page shows an outdated version.
    onSettled: () => Promise.all(QUERY_KEYS_TO_REFRESH.map((key) => queryClient.invalidateQueries({ queryKey: [key] }))),
  });
  const action = mutation.variables?.action;
  return {
    runningAction: mutation.isPending ? action : undefined,
    failure: mutation.error && action ? { action, error: mutation.error } : undefined,
    success: mutation.data && action ? { action, version: mutation.data } : undefined,
    clear: mutation.reset,
    perform: (command: PolicyCommand, onSuccess?: () => void) => mutation.mutate(command, { onSuccess }),
  };
}

export type PolicyActions = ReturnType<typeof usePolicyActions>;
