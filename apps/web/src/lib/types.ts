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

export const SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"] as const;
export type Severity = (typeof SEVERITIES)[number];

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

/** Each request of a batch has its own result: one that fails does not stop the others. */
export interface RequestBatchResult {
  request_id: string;
  is_successful: boolean;
  /** Why this request was left as it is. */
  error: string | null;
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

export type AgentToolName =
  | "find_employee"
  | "list_job_roles"
  | "simulate_change"
  | "get_employee_access"
  | "get_role_baseline"
  | "read_policy"
  | "search_policy";

export type AgentEngine = "LLM" | "RULE_BASED";

/** In the order a run lists its counts. NO_CHANGE: only named in the message, for example to receive a handover. */
export const AGENT_OUTCOMES = ["DRAFT_CREATED", "PROPOSED", "NEEDS_CLARIFICATION", "BLOCKED", "NO_CHANGE"] as const;
export type AgentOutcome = (typeof AGENT_OUTCOMES)[number];

/** Steps that always stay with people; the agent has no tool for them. */
export type HumanOnlyAction = "SUBMIT_FOR_APPROVAL" | "EXECUTE" | "REJECT" | "ROLLBACK";

export type ClarificationCode =
  | "REQUEST_TYPE_UNCLEAR"
  | "EMPLOYEE_NOT_FOUND"
  | "EMPLOYEE_AMBIGUOUS"
  | "EMPLOYEE_MISMATCH"
  | "EMPLOYEE_TERMINATED"
  | "ROLE_UNCLEAR"
  | "QUESTION"
  | "TOO_MANY_PEOPLE"
  | "CHECK_FAILED";

export interface AgentClarification {
  code: ClarificationCode;
  /** Free text: a question of the LLM, or why the check failed (CHECK_FAILED). */
  question: string | null;
  /** What the person can click on. The agent never picks one itself. */
  employee_options: Employee[];
  role_options: JobRole[];
  /** Only for TOO_MANY_PEOPLE. */
  limit: number | null;
}

/** An employee as the agent sees one: without the email. */
export type EmployeeSummary = Omit<Employee, "email">;

export interface JobRoleOption extends JobRole {
  aliases: string[];
}

export interface EmployeeAccess {
  employee_id: string;
  permissions: Entitlement[];
  owned_assets: string[];
}

interface ToolCall<Tool extends AgentToolName, Arguments, Output> {
  is_successful: true;
  tool: Tool;
  arguments: Arguments;
  output: Output;
}

/** The API validated the arguments of these calls, so their shape follows from the tool. */
type SuccessfulCall =
  | ToolCall<"find_employee", { query: string }, EmployeeSummary[]>
  | ToolCall<"list_job_roles", Record<string, never>, JobRoleOption[]>
  | ToolCall<"simulate_change", CreateRequestInput, DryRunResult>
  | ToolCall<"get_employee_access", { employee_id: string }, EmployeeAccess>
  | ToolCall<"get_role_baseline", JobRole, Entitlement[]>
  | ToolCall<"read_policy", { document: string }, string>
  | ToolCall<"search_policy", { query: string }, PolicyPassage[]>;

interface FailedCall {
  is_successful: false;
  tool: AgentToolName;
  arguments: Record<string, unknown>;
  /** The error message. */
  output: string;
}

export type AgentStep = (SuccessfulCall | FailedCall) & { elapsed_ms: number };

/** One person of the message. Everyone the message names has an item, whatever became of it. */
export interface AgentRunItem {
  position: number;
  /** The person as the message wrote them. */
  mention: string;
  text: string;
  outcome: AgentOutcome;
  employee: Employee | null;
  request_type: RequestType | null;
  to_role: JobRole | null;
  handover_keep_old_access: boolean;
  reason: string | null;
  avoided_rule_ids: string[];
  simulation: DryRunResult | null;
  clarification: AgentClarification | null;
  rationale: string | null;
  request_id: string | null;
}

/** The answer for one item. What is left out keeps the value the agent already understood. */
export interface ResolveRunItemInput {
  employee_id?: string;
  request_type?: RequestType;
  to_role?: JobRole;
}

export interface AgentRun {
  id: string;
  message: string;
  engine: AgentEngine;
  is_fallback: boolean;
  steps: AgentStep[];
  items: AgentRunItem[];
  /** Only when the message as a whole could not be used; there are no items then. */
  clarification: AgentClarification | null;
  created_by: string;
  created_by_id: string;
  created_at: string;
  elapsed_ms: number;
}

export interface UpdateAgentConfigurationInput {
  is_enabled: boolean;
  can_create_drafts: boolean;
  model: string;
  max_tool_calls: number;
  max_people_per_run: number;
  enabled_tools: AgentToolName[];
}

export interface AgentConfiguration extends UpdateAgentConfigurationInput {
  updated_by: string | null;
  updated_at: string | null;
}

export interface AgentTool {
  name: AgentToolName;
  is_required: boolean;
}

export interface AgentOverview {
  configuration: AgentConfiguration;
  engine: AgentEngine;
  available_models: string[];
  tools: AgentTool[];
  forbidden_actions: HumanOnlyAction[];
  min_tool_calls: number;
  max_tool_calls: number;
  min_people_per_run: number;
  max_people_per_run: number;
}

/** One side of a SoD rule. Without `permission` it covers every permission but the excluded ones. */
export interface PermissionMatcher {
  system: SystemType;
  resources: string[];
  permission: string | null;
  excluded_permissions: string[];
}

export interface SodRule {
  rule_id: string;
  severity: Severity;
  title: string;
  first: PermissionMatcher;
  second: PermissionMatcher;
  risk: string;
  remediation: string;
  is_enabled: boolean;
}

export interface RoleBaseline extends JobRole {
  aliases: string[];
  permissions: Entitlement[];
  is_enabled: boolean;
}

export interface HighRiskEntitlement {
  system: SystemType;
  resource: string | null;
  permission: string | null;
  is_enabled: boolean;
}

/** A section of a policy document found by the policy search. EMBEDDING: by meaning; KEYWORD: by words. */
export interface PolicyPassage {
  document: string;
  heading: string;
  content: string;
  score: number;
  method: "EMBEDDING" | "KEYWORD";
}

export interface AccessPolicy {
  version: string;
  role_baselines: RoleBaseline[];
  high_risk_entitlements: HighRiskEntitlement[];
  sod_rules: SodRule[];
}

export type PolicyVersionStatus = "DRAFT" | "PENDING_APPROVAL" | "ACTIVE" | "SUPERSEDED" | "REJECTED" | "DISCARDED";

export interface PolicyFieldChange {
  field: "severity" | "title" | "first" | "second" | "risk" | "remediation" | "permissions" | "aliases";
  before: string | null;
  after: string | null;
}

export interface PolicyChange {
  section: "SOD_RULE" | "ROLE_BASELINE" | "HIGH_RISK";
  kind: "ADDED" | "UPDATED" | "ENABLED" | "DISABLED" | "REMOVED";
  key: string;
  label: string;
  fields: PolicyFieldChange[];
}

export interface PolicyVersionSummary {
  number: number;
  /** Grows with every save. Writers send the one they saw, so nobody overwrites or approves unseen text. */
  revision: number;
  status: PolicyVersionStatus;
  restored_from: number | null;
  changes: PolicyChange[];
  created_by: string | null;
  created_at: string | null;
  updated_at: string | null;
  change_note: string | null;
  submitted_by: string | null;
  submitted_at: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  review_note: string | null;
}

export interface PolicyVersion extends PolicyVersionSummary {
  policy: AccessPolicy;
}

export interface PolicyOverview {
  active: PolicyVersion;
  /** The one version being drafted or waiting for approval. */
  open: PolicyVersion | null;
  can_review: boolean;
}

export interface PolicyViolation {
  employee_id: string;
  employee_name: string;
  rule_id: string;
  severity: Severity;
  title: string;
}

export interface PolicyFinding {
  employee_id: string;
  employee_name: string;
  system: SystemType;
  kind: DriftAlert["kind"];
  severity: Severity;
  detail: string;
}

export interface PolicyImpact {
  compared_with: number;
  new_violations: PolicyViolation[];
  resolved_violations: PolicyViolation[];
  new_findings: PolicyFinding[];
  changed_findings: PolicyFinding[];
  resolved_findings: PolicyFinding[];
  baseline_conflicts: { job_role: JobRole; rule_id: string; severity: Severity }[];
}

/** The version a person looked at when they decided. */
export type PolicyVersionRef = Pick<PolicyVersionSummary, "number" | "revision">;

/** What to show of a list. Same contract as apps/api/app/schemas/page.py. */
export interface PageQuery {
  limit: number;
  offset: number;
  search: string;
}

export interface Page<T> {
  items: T[];
  /** Rows that match the search, on all pages together. */
  total: number;
  limit: number;
  offset: number;
}

export interface DriftAlertPage extends Page<DriftAlert> {
  /** Unresolved alerts of the whole company, whatever page or search is on screen. */
  summary: { open_ghost_accounts: number; open_excess_access: number; open_critical: number };
}

export interface Api {
  login(role: Role): Promise<Session>;
  listRoles(): Promise<JobRole[]>;
  listEmployees(query: PageQuery): Promise<Page<Employee>>;
  listRequests(query: PageQuery): Promise<Page<AccessRequest>>;
  getRequest(id: string): Promise<AccessRequest>;
  createRequest(input: CreateRequestInput): Promise<AccessRequest>;
  runDryRun(id: string): Promise<AccessRequest>;
  submitForApproval(id: string): Promise<AccessRequest>;
  approve(id: string): Promise<AccessRequest>;
  reject(id: string): Promise<AccessRequest>;
  rollback(id: string): Promise<AccessRequest>;
  /** Runs the dry-run of each draft, then submits it. A CRITICAL conflict stops that request only. */
  submitRequests(ids: string[]): Promise<RequestBatchResult[]>;
  /** Only for requests without any SoD conflict; the others are reviewed one by one. */
  approveRequests(ids: string[]): Promise<RequestBatchResult[]>;
  listAlerts(query: PageQuery): Promise<DriftAlertPage>;
  remediateAlert(id: string): Promise<AccessRequest>;
  listAuditLogs(query: PageQuery): Promise<Page<AuditLog>>;
  getAgentOverview(): Promise<AgentOverview>;
  updateAgentConfiguration(input: UpdateAgentConfigurationInput): Promise<AgentConfiguration>;
  getPolicyOverview(): Promise<PolicyOverview>;
  listPolicyVersions(query: PageQuery): Promise<Page<PolicyVersionSummary>>;
  getPolicyVersion(number: number): Promise<PolicyVersion>;
  previewPolicyImpact(number: number): Promise<PolicyImpact>;
  /** `expectedRevision` is null only when this save starts a new draft. */
  savePolicyDraft(policy: AccessPolicy, expectedRevision: number | null): Promise<PolicyVersion>;
  restorePolicyVersion(number: number): Promise<PolicyVersion>;
  submitPolicy(version: PolicyVersionRef, note: string): Promise<PolicyVersion>;
  withdrawPolicy(version: PolicyVersionRef): Promise<PolicyVersion>;
  discardPolicy(version: PolicyVersionRef): Promise<PolicyVersion>;
  approvePolicy(version: PolicyVersionRef, note: string | null): Promise<PolicyVersion>;
  rejectPolicy(version: PolicyVersionRef, note: string): Promise<PolicyVersion>;
  listAgentRuns(query: PageQuery): Promise<Page<AgentRun>>;
  runAgent(message: string): Promise<AgentRun>;
  resolveRunItem(runId: string, position: number, answer: ResolveRunItemInput): Promise<AgentRun>;
}
