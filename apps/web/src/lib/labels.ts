import type { ChangeAction, Entitlement, JobRole, SystemType } from "@/lib/types";

// UI copy lives in src/messages/<locale>.json (next-intl). This module keeps what is not translatable:
// product names, symbols and styles. Locale-aware dates: `useFormatDateTime()`.

export const NO_VALUE = "—";

/** Product names: proper nouns, identical in every locale. */
export const SYSTEM_LABEL: Record<SystemType, string> = {
  GOOGLE_WORKSPACE: "Google Workspace",
  GITHUB: "GitHub",
  JIRA: "Jira",
  ERP: "ERP",
};

export const entitlementLabel = (x: Entitlement) => `${SYSTEM_LABEL[x.system]} / ${x.resource}: ${x.permission}`;

/** Sign and colours of a diff row; its label is `changeAction.<ACTION>` in the message catalog. */
export const ACTION_STYLE: Record<ChangeAction, { sign: string; rowClass: string; textClass: string }> = {
  ADD: { sign: "+", rowClass: "bg-success/5", textClass: "text-success" },
  KEEP: { sign: "=", rowClass: "", textClass: "text-muted-foreground" },
  REVOKE: { sign: "−", rowClass: "bg-destructive/5", textClass: "text-destructive" },
};

export const formatJobRole = (role: JobRole | null) => (role ? `${role.department} / ${role.title}` : NO_VALUE);
