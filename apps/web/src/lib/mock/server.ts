// In-browser fake of apps/api. State lives in memory and resets on page reload.
import { blastRadius, checkSod, entitlementsAfter, explainRisk, planDiff } from "@/lib/mock/engine";
import { paginate } from "@/lib/mock/paging";
import { ALERTS, ASSETS, EMPLOYEES, HOLDINGS, JOB_ROLES } from "@/lib/mock/seed";
import { readSession } from "@/lib/session";
import type {
  AccessRequest,
  Api,
  AuditLog,
  CreateRequestInput,
  DriftAlert,
  Employee,
  Entitlement,
  RequestBatchResult,
  RequestStatus,
  Role,
  Session,
} from "@/lib/types";

const DEMO_USERS: Record<Role, string> = {
  HR_MANAGER: "Trần Thu Hằng (HR Manager)",
  IT_ADMIN: "Phan Đức Long (IT Admin)",
};

const clone = <T>(value: T): T => structuredClone(value);
const delay = (ms = 250) => new Promise((resolve) => setTimeout(resolve, ms));

function fnv1a(text: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h.toString(16).padStart(8, "0");
}

const holdings: Record<string, Entitlement[]> = clone(HOLDINGS);
const snapshots: Record<string, { entitlements: Entitlement[]; employee: Employee }> = {};
const employees: Employee[] = clone(EMPLOYEES);
const alerts: DriftAlert[] = clone(ALERTS);
const logs: AuditLog[] = [];
const requests: AccessRequest[] = [];
let seq = 1003;

function currentActor(): { name: string; role: AuditLog["actor_role"] } {
  const session = readSession();
  return session ? { name: session.name, role: session.role } : { name: "anonymous", role: "SYSTEM" };
}

function appendLog(
  action: string,
  requestId: string | null,
  detail: string,
  actor = currentActor(),
  at = new Date().toISOString(),
) {
  const prev_hash = logs.at(-1)?.hash ?? "0".repeat(16);
  const body = `${prev_hash}|${at}|${actor.name}|${action}|${requestId}|${detail}`;
  logs.push({
    id: `LOG-${String(logs.length + 1).padStart(4, "0")}`,
    at,
    actor: actor.name,
    actor_role: actor.role,
    action,
    request_id: requestId,
    detail,
    prev_hash,
    hash: fnv1a(body) + fnv1a(`${body}#`),
  });
}

function findRequest(id: string): AccessRequest {
  const request = requests.find((r) => r.id === id);
  if (!request) throw new Error(`Không tìm thấy yêu cầu ${id}`);
  return request;
}

function requireStatus(request: AccessRequest, ...allowed: RequestStatus[]) {
  if (!allowed.includes(request.status))
    throw new Error(`Không thể thực hiện khi yêu cầu đang ở trạng thái ${request.status}.`);
}

function requireItAdmin() {
  if (readSession()?.role !== "IT_ADMIN") throw new Error("Chỉ IT_ADMIN được thực hiện thao tác này (HITL).");
}

function buildRequest(input: CreateRequestInput, createdBy: string, createdAt: string): AccessRequest {
  const employee = employees.find((e) => e.id === input.employee_id);
  if (!employee) throw new Error(`Không tìm thấy nhân sự ${input.employee_id}`);
  const currentRole = { department: employee.department, title: employee.title };
  return {
    id: `REQ-${++seq}`,
    type: input.type,
    status: "DRAFT",
    employee: clone(employee),
    from_role: input.type === "ONBOARDING" ? null : currentRole,
    to_role: input.type === "OFFBOARDING" ? null : input.to_role,
    handover_keep_old_access: input.type === "INTERNAL_TRANSFER" && input.handover_keep_old_access,
    reason: input.reason,
    created_by: createdBy,
    created_at: createdAt,
    dry_run: null,
  };
}

function saveEmployee(changes: Pick<Employee, "id"> & Partial<Employee>) {
  const employee = employees.find((candidate) => candidate.id === changes.id);
  if (employee) Object.assign(employee, changes);
}

/** Same rule as the API: executing a request also updates the HR record. */
function applyToEmployeeRecord({ type, employee, to_role }: AccessRequest) {
  if (type === "OFFBOARDING") saveEmployee({ id: employee.id, status: "TERMINATED" });
  else if (to_role) saveEmployee({ id: employee.id, ...to_role, status: "ACTIVE" });
}

// The agent and the rule versions need the backend; a fake one would show answers nobody computed.
async function rejectBackendOnlyCall(): Promise<never> {
  await delay();
  throw new Error("Mock mode không có agent và bộ luật. Đặt NEXT_PUBLIC_USE_MOCK=false và chạy apps/api để dùng.");
}

function computeDryRun(request: AccessRequest) {
  const diff = planDiff(request, holdings[request.employee.id] ?? []);
  const sod_violations = checkSod(entitlementsAfter(diff));
  const blast_radius = blastRadius(diff, ASSETS[request.employee.id] ?? []);
  request.dry_run = {
    generated_at: new Date().toISOString(),
    diff,
    blast_radius,
    sod_violations,
    ai_explanation: explainRisk(request, sod_violations, blast_radius),
  };
  const count = (a: string) => diff.filter((d) => d.action === a).length;
  return `+${count("ADD")} thêm, =${count("KEEP")} giữ, -${count("REVOKE")} thu hồi; ${sod_violations.length} xung đột SoD; ${blast_radius.length} tài nguyên bị ảnh hưởng`;
}

// ---- seed ----------------------------------------------------------------
(function seed() {
  const hr = { name: DEMO_USERS.HR_MANAGER, role: "HR_MANAGER" as const };
  const system = { name: "drift-detector", role: "SYSTEM" as const };
  const inputs: [CreateRequestInput, string][] = [
    [
      { type: "ONBOARDING", employee_id: "E001", to_role: { department: "Engineering", title: "Software Engineer" }, handover_keep_old_access: false, reason: "Nhân sự mới, bắt đầu 21/12/2026" },
      "2026-12-15T02:10:00.000Z",
    ],
    [
      { type: "INTERNAL_TRANSFER", employee_id: "E002", to_role: { department: "Finance", title: "Finance Manager" }, handover_keep_old_access: true, reason: "Thăng chức, hiệu lực 01/01/2027" },
      "2026-12-16T03:30:00.000Z",
    ],
    [
      { type: "OFFBOARDING", employee_id: "E003", to_role: null, handover_keep_old_access: false, reason: "Nghỉ việc, ngày làm việc cuối 19/12/2026" },
      "2026-12-17T08:45:00.000Z",
    ],
  ];
  seq = 1000;
  for (const [input, at] of inputs) {
    const request = buildRequest(input, hr.name, at);
    requests.push(request);
    appendLog("REQUEST_CREATED", request.id, `${request.type} cho ${request.employee.full_name}`, hr, at);
  }
  const offboarding = requests[2];
  appendLog("DRY_RUN", offboarding.id, computeDryRun(offboarding), hr, "2026-12-17T08:46:00.000Z");
  offboarding.status = "PENDING_HITL";
  appendLog("SUBMITTED_FOR_APPROVAL", offboarding.id, "Chờ IT_ADMIN duyệt", hr, "2026-12-17T08:50:00.000Z");
  appendLog("DRIFT_SCAN", null, `Phát hiện ${alerts.length} cảnh báo ghost account / access drift`, system, "2026-12-18T07:00:00.000Z");
})();

// ---- handlers ------------------------------------------------------------
async function transition(id: string, change: (request: AccessRequest) => void): Promise<AccessRequest> {
  await delay();
  const request = findRequest(id);
  change(request);
  return clone(request);
}

const errorText = (error: unknown) => (error instanceof Error ? error.message : String(error));
const listRuleIds = (request: AccessRequest) => request.dry_run?.sod_violations.map((violation) => violation.rule_id) ?? [];

/** Same rule as the API: each request has its own result, and one that fails does not stop the others. */
async function runBatch(ids: string[], action: (id: string) => Promise<unknown>): Promise<RequestBatchResult[]> {
  const results: RequestBatchResult[] = [];
  for (const id of ids) {
    try {
      await action(id);
      results.push({ request_id: id, is_successful: true, error: null });
    } catch (error) {
      results.push({ request_id: id, is_successful: false, error: errorText(error) });
    }
  }
  return results;
}

export const mockApi: Api = {
  async login(role) {
    await delay(150);
    const session: Session = { token: `mock-token-${role.toLowerCase()}`, role, name: DEMO_USERS[role] };
    appendLog("LOGIN", null, `Đăng nhập demo với vai trò ${role}`, { name: session.name, role });
    return session;
  },

  async listRoles() {
    await delay(50);
    return clone(JOB_ROLES);
  },

  async listEmployees(query) {
    await delay(100);
    return paginate(employees, query, (e) => [e.id, e.full_name, e.email, e.department, e.title]);
  },

  async listRequests(query) {
    await delay();
    return paginate([...requests].reverse(), query, (r) => [r.id, r.employee.id, r.employee.full_name, r.employee.email]);
  },

  async getRequest(id) {
    await delay();
    return clone(findRequest(id));
  },

  async createRequest(input) {
    await delay();
    const request = buildRequest(input, currentActor().name, new Date().toISOString());
    requests.push(request);
    appendLog("REQUEST_CREATED", request.id, `${request.type} cho ${request.employee.full_name}`);
    return clone(request);
  },

  runDryRun: (id) =>
    transition(id, (request) => {
      requireStatus(request, "DRAFT", "DRY_RUN");
      appendLog("DRY_RUN", request.id, computeDryRun(request));
      request.status = "DRY_RUN";
    }),

  submitForApproval: (id) =>
    transition(id, (request) => {
      requireStatus(request, "DRY_RUN");
      request.status = "PENDING_HITL";
      appendLog("SUBMITTED_FOR_APPROVAL", request.id, "Chờ IT_ADMIN duyệt");
    }),

  approve: (id) =>
    transition(id, (request) => {
      requireItAdmin();
      requireStatus(request, "PENDING_HITL");
      const blocking = request.dry_run?.sod_violations.filter((v) => v.severity === "CRITICAL") ?? [];
      if (blocking.length > 0) {
        appendLog("EXECUTE_BLOCKED", request.id, `Rule Engine chặn: ${blocking.map((v) => v.rule_id).join(", ")}`);
        throw new Error(`Bị Rule Engine chặn do xung đột CRITICAL: ${blocking.map((v) => v.rule_id).join(", ")}.`);
      }
      const employeeId = request.employee.id;
      const employee = employees.find((candidate) => candidate.id === employeeId) ?? request.employee;
      snapshots[request.id] = clone({ entitlements: holdings[employeeId] ?? [], employee });
      applyToEmployeeRecord(request);
      holdings[employeeId] = entitlementsAfter(request.dry_run!.diff);
      request.status = "EXECUTED";
      appendLog("APPROVED_AND_EXECUTED", request.id, `Đã áp dụng ${request.dry_run!.diff.length} thay đổi trên 4 hệ thống`);
      for (const alert of alerts) if (alert.remediation_request_id === request.id) alert.status = "RESOLVED";
    }),

  reject: (id) =>
    transition(id, (request) => {
      requireItAdmin();
      requireStatus(request, "PENDING_HITL");
      request.status = "REJECTED";
      appendLog("REJECTED", request.id, "IT_ADMIN từ chối yêu cầu");
    }),

  rollback: (id) =>
    transition(id, (request) => {
      requireItAdmin();
      requireStatus(request, "EXECUTED");
      const { entitlements, employee } = snapshots[request.id];
      holdings[employee.id] = entitlements;
      saveEmployee(employee);
      request.status = "ROLLED_BACK";
      appendLog("ROLLED_BACK", request.id, "Khôi phục quyền về snapshot trước khi thực thi");
    }),

  submitRequests: (ids) =>
    runBatch(ids, async (id) => {
      const request = findRequest(id).status === "DRAFT" ? await mockApi.runDryRun(id) : findRequest(id);
      const isBlocked = request.dry_run?.sod_violations.some((violation) => violation.severity === "CRITICAL");
      if (isBlocked) throw new Error(`Xung đột CRITICAL (${listRuleIds(request).join(", ")}) nên chưa gửi duyệt.`);
      await mockApi.submitForApproval(id);
    }),

  approveRequests: (ids) =>
    runBatch(ids, async (id) => {
      const ruleIds = listRuleIds(findRequest(id));
      if (ruleIds.length > 0) throw new Error(`Có cảnh báo SoD (${ruleIds.join(", ")}): cần mở yêu cầu và duyệt riêng.`);
      await mockApi.approve(id);
    }),

  async listAlerts(query) {
    await delay();
    const open = alerts.filter((a) => a.status !== "RESOLVED");
    const openFirst = [...open, ...alerts.filter((a) => a.status === "RESOLVED")];
    return {
      ...paginate(openFirst, query, (a) => [a.id, a.employee.id, a.employee.full_name, a.employee.email, a.system, a.detail]),
      summary: {
        open_ghost_accounts: open.filter((a) => a.kind === "GHOST_ACCOUNT").length,
        open_excess_access: open.filter((a) => a.kind === "EXCESS_ACCESS").length,
        open_critical: open.filter((a) => a.severity === "CRITICAL").length,
      },
    };
  },

  async remediateAlert(id) {
    await delay();
    const alert = alerts.find((a) => a.id === id);
    if (!alert) throw new Error(`Không tìm thấy cảnh báo ${id}`);
    if (alert.remediation_request_id) return clone(findRequest(alert.remediation_request_id));

    const { employee } = alert;
    const request = buildRequest(
      alert.kind === "GHOST_ACCOUNT"
        ? { type: "OFFBOARDING", employee_id: employee.id, to_role: null, handover_keep_old_access: false, reason: `Thu hồi ghost account (${alert.id})` }
        : {
            type: "INTERNAL_TRANSFER",
            employee_id: employee.id,
            to_role: { department: employee.department, title: employee.title },
            handover_keep_old_access: false,
            reason: `Đưa quyền về baseline vai trò, khắc phục drift (${alert.id})`,
          },
      currentActor().name,
      new Date().toISOString(),
    );
    requests.push(request);
    for (const other of alerts)
      if (other.employee.id === employee.id && other.kind === alert.kind) {
        other.status = "REMEDIATING";
        other.remediation_request_id = request.id;
      }
    appendLog("REMEDIATION_CREATED", request.id, `Tạo từ cảnh báo ${alert.id} (${alert.kind})`);
    return clone(request);
  },

  async listAuditLogs(query) {
    await delay();
    return paginate([...logs].reverse(), query, (l) => [l.id, l.actor, l.actor_role, l.action, l.request_id, l.detail]);
  },

  getAgentOverview: rejectBackendOnlyCall,
  updateAgentConfiguration: rejectBackendOnlyCall,
  getPolicyOverview: rejectBackendOnlyCall,
  listPolicyVersions: rejectBackendOnlyCall,
  getPolicyVersion: rejectBackendOnlyCall,
  previewPolicyImpact: rejectBackendOnlyCall,
  savePolicyDraft: rejectBackendOnlyCall,
  restorePolicyVersion: rejectBackendOnlyCall,
  submitPolicy: rejectBackendOnlyCall,
  withdrawPolicy: rejectBackendOnlyCall,
  discardPolicy: rejectBackendOnlyCall,
  approvePolicy: rejectBackendOnlyCall,
  rejectPolicy: rejectBackendOnlyCall,
  listAgentRuns: rejectBackendOnlyCall,
  runAgent: rejectBackendOnlyCall,
  resolveRunItem: rejectBackendOnlyCall,
};
