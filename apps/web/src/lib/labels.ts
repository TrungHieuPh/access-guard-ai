import type { ChangeAction, Entitlement, JobRole, RequestType, SystemType } from "@/lib/types";

export const NO_VALUE = "—";

export const SYSTEM_LABEL: Record<SystemType, string> = {
  GOOGLE_WORKSPACE: "Google Workspace",
  GITHUB: "GitHub",
  JIRA: "Jira",
  ERP: "ERP",
};

export const entitlementLabel = (x: Entitlement) => `${SYSTEM_LABEL[x.system]} / ${x.resource}: ${x.permission}`;

export const REQUEST_TYPE_LABEL: Record<RequestType, string> = {
  ONBOARDING: "Onboarding",
  INTERNAL_TRANSFER: "Internal Transfer",
  OFFBOARDING: "Offboarding",
};

export const ACTION_META: Record<ChangeAction, { sign: string; label: string; rowClass: string; textClass: string }> = {
  ADD: { sign: "+", label: "Thêm", rowClass: "bg-success/5", textClass: "text-success" },
  KEEP: { sign: "=", label: "Giữ", rowClass: "", textClass: "text-muted-foreground" },
  REVOKE: { sign: "−", label: "Thu hồi", rowClass: "bg-destructive/5", textClass: "text-destructive" },
};

export const formatJobRole = (role: JobRole | null) => (role ? `${role.department} / ${role.title}` : NO_VALUE);

export const formatDateTime = (iso: string) =>
  new Date(iso).toLocaleString("vi-VN", { dateStyle: "short", timeStyle: "short" });
