import axios from "axios";

import { mockApi } from "@/lib/mock/server";
import { readSession } from "@/lib/session";
import type { AccessRequest, Api } from "@/lib/types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// The mock runs in the browser so the UI can be demoed before the backend endpoints exist.
// Set NEXT_PUBLIC_USE_MOCK=false once apps/api implements the contract below.
export const USE_MOCK = (process.env.NEXT_PUBLIC_USE_MOCK ?? "true") === "true";

export const http = axios.create({ baseURL: API_URL, timeout: 15_000 });

http.interceptors.request.use((config) => {
  const session = readSession();
  if (session) config.headers.Authorization = `Bearer ${session.token}`;
  return config;
});

const data = <T>(promise: Promise<{ data: T }>) => promise.then((res) => res.data);
const requestAction = (id: string, action: string) =>
  data(http.post<AccessRequest>(`/requests/${id}/${action}`));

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
};

export const api: Api = USE_MOCK ? mockApi : remoteApi;

const HTTP_NOT_FOUND = 404;

/** True when the API has no such endpoint or resource, as opposed to a failed call. */
export function isNotFoundError(error: unknown): boolean {
  return axios.isAxiosError(error) && error.response?.status === HTTP_NOT_FOUND;
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    return typeof detail === "string" ? detail : error.message;
  }
  return error instanceof Error ? error.message : String(error);
}
