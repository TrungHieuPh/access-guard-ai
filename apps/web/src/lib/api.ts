import axios from "axios";

import { mockApi } from "@/lib/mock/server";
import { readSession } from "@/lib/session";
import type { AccessRequest, Api, PolicyVersion, PolicyVersionRef } from "@/lib/types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Default: call apps/api. Set NEXT_PUBLIC_USE_MOCK=true to demo the UI with the in-browser mock (no backend).
export const USE_MOCK = (process.env.NEXT_PUBLIC_USE_MOCK ?? "false") === "true";

// The agent makes several LLM calls per run; the API stops planning after 45 seconds and falls back to rules.
const AGENT_RUN_TIMEOUT_MS = 60_000;
const AGENT_RUN_HISTORY_LIMIT = 100;
const POLICY_VERSION_LIMIT = 100;

export const http = axios.create({ baseURL: API_URL, timeout: 15_000 });

http.interceptors.request.use((config) => {
  const session = readSession();
  if (session) config.headers.Authorization = `Bearer ${session.token}`;
  return config;
});

const data = <T>(promise: Promise<{ data: T }>) => promise.then((res) => res.data);
const requestAction = (id: string, action: string) =>
  data(http.post<AccessRequest>(`/requests/${id}/${action}`));
const policyAction = ({ number, revision }: PolicyVersionRef, action: string, note?: string | null) =>
  data(http.post<PolicyVersion>(`/policy/versions/${number}/${action}`, { expected_revision: revision, note }));

const remoteApi: Api = {
  login: (role) => data(http.post("/auth/login", { role })),
  listRoles: () => data(http.get("/roles")),
  listEmployees: () => data(http.get("/employees")),
  listRequests: () => data(http.get("/requests")),
  getRequest: (id) => data(http.get(`/requests/${id}`)),
  createRequest: (input) => data(http.post("/requests", input)),
  runDryRun: (id) => requestAction(id, "dry-run"),
  submitForApproval: (id) => requestAction(id, "submit"),
  approve: (id) => requestAction(id, "approve"),
  reject: (id) => requestAction(id, "reject"),
  rollback: (id) => requestAction(id, "rollback"),
  listAlerts: () => data(http.get("/alerts")),
  remediateAlert: (id) => data(http.post(`/alerts/${id}/remediate`)),
  listAuditLogs: () => data(http.get("/audit-logs")),
  getAgentOverview: () => data(http.get("/agent")),
  updateAgentConfiguration: (input) => data(http.put("/agent/configuration", input)),
  getPolicyOverview: () => data(http.get("/policy")),
  listPolicyVersions: () => data(http.get("/policy/versions", { params: { limit: POLICY_VERSION_LIMIT } })),
  getPolicyVersion: (number) => data(http.get(`/policy/versions/${number}`)),
  previewPolicyImpact: (number) => data(http.get(`/policy/versions/${number}/impact`)),
  savePolicyDraft: (policy, expectedRevision) =>
    data(http.put("/policy/draft", { policy, expected_revision: expectedRevision })),
  restorePolicyVersion: (number) => data(http.post(`/policy/versions/${number}/restore`)),
  submitPolicy: (version, note) => policyAction(version, "submit", note),
  withdrawPolicy: (version) => policyAction(version, "withdraw"),
  discardPolicy: (version) => policyAction(version, "discard"),
  approvePolicy: (version, note) => policyAction(version, "approve", note),
  rejectPolicy: (version, note) => policyAction(version, "reject", note),
  listAgentRuns: () => data(http.get("/agent/runs", { params: { limit: AGENT_RUN_HISTORY_LIMIT } })),
  runAgent: (message) => data(http.post("/agent/runs", { message }, { timeout: AGENT_RUN_TIMEOUT_MS })),
};

export const api: Api = USE_MOCK ? mockApi : remoteApi;

const HTTP_NOT_FOUND = 404;

/** True when the API has no such endpoint or resource, as opposed to a failed call. */
export function isNotFoundError(error: unknown): boolean {
  return axios.isAxiosError(error) && error.response?.status === HTTP_NOT_FOUND;
}

/** FastAPI sends a string for domain errors and a list of `{ msg }` when the body itself is invalid (422). */
function readErrorDetail(detail: unknown): string | null {
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return null;
  const messages = detail.map((item: { msg?: unknown }) => item?.msg).filter((message) => typeof message === "string");
  return messages.join("; ") || null;
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) return readErrorDetail(error.response?.data?.detail) ?? error.message;
  return error instanceof Error ? error.message : String(error);
}
