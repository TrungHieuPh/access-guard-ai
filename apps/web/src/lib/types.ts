// API contract shared by the real backend (apps/api) and the in-browser mock.
// Keep these in step with apps/api/app/schemas.

export type Role = "HR_MANAGER" | "IT_ADMIN";

export type RequestType = "ONBOARDING" | "INTERNAL_TRANSFER" | "OFFBOARDING";

export type RequestStatus =
  | "DRAFT"
  | "DRY_RUN"
  | "PENDING_HITL"
  | "EXECUTED"
  | "ROLLED_BACK"
  | "REJECTED";

export const SYSTEMS = ["GOOGLE_WORKSPACE", "GITHUB", "JIRA", "ERP"] as const;
export type SystemType = (typeof SYSTEMS)[number];

export type ChangeAction = "ADD" | "KEEP" | "REVOKE";

export type Severity = "CRITICAL" | "HIGH" | "MEDIUM";

export interface Session {
  token: string;
  role: Role;
  name: string;
}

export interface JobRole {
  department: string;
  title: string;
}

export interface Entitlement {
  system: SystemType;
  resource: string;
  permission: string;
}

export interface Employee {
  id: string;
  full_name: string;
  email: string;
  department: string;
  title: string;
  status: "ACTIVE" | "TERMINATED";
}

export interface DiffItem extends Entitlement {
  action: ChangeAction;
  note?: string | null;
}

export interface ImpactedResource {
  system: SystemType;
  kind: "REPO" | "PULL_REQUEST" | "TICKET" | "DRIVE" | "CALENDAR" | "ERP_DOCUMENT";
  name: string;
  detail?: string | null;
}

export interface SodViolation {
  rule_id: string;
  severity: Severity;
  title: string;
  conflicting: [Entitlement, Entitlement];
}

export interface AiExplanation {
  summary: string;
  recommendations: string[];
  citations: string[];
}

export interface DryRunResult {
  generated_at: string;
  diff: DiffItem[];
  blast_radius: ImpactedResource[];
  sod_violations: SodViolation[];
  ai_explanation: AiExplanation | null;
}

export interface AccessRequest {
  id: string;
  type: RequestType;
  status: RequestStatus;
  employee: Employee;
  from_role: JobRole | null;
  to_role: JobRole | null;
  handover_keep_old_access: boolean;
  reason: string | null;
  created_by: string;
  created_at: string;
  dry_run: DryRunResult | null;
}

export interface CreateRequestInput {
  type: RequestType;
  employee_id: string;
  to_role: JobRole | null;
  handover_keep_old_access: boolean;
  reason: string | null;
}

export interface DriftAlert {
  id: string;
  kind: "GHOST_ACCOUNT" | "EXCESS_ACCESS";
  severity: Severity;
  employee: Employee;
  system: SystemType;
  detail: string;
  detected_at: string;
  status: "OPEN" | "REMEDIATING" | "RESOLVED";
  remediation_request_id: string | null;
}

export interface AuditLog {
  id: string;
  at: string;
  actor: string;
  actor_role: Role | "SYSTEM";
  action: string;
  request_id: string | null;
  detail: string;
  prev_hash: string;
  hash: string;
}

export interface Api {
  login(role: Role): Promise<Session>;
  listRoles(): Promise<JobRole[]>;
  listEmployees(): Promise<Employee[]>;
  listRequests(): Promise<AccessRequest[]>;
  getRequest(id: string): Promise<AccessRequest>;
  createRequest(input: CreateRequestInput): Promise<AccessRequest>;
  runDryRun(id: string): Promise<AccessRequest>;
  submitForApproval(id: string): Promise<AccessRequest>;
  approve(id: string): Promise<AccessRequest>;
  reject(id: string): Promise<AccessRequest>;
  rollback(id: string): Promise<AccessRequest>;
  listAlerts(): Promise<DriftAlert[]>;
  remediateAlert(id: string): Promise<AccessRequest>;
  listAuditLogs(): Promise<AuditLog[]>;
}
