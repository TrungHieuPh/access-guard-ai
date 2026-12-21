import type { DriftAlert, Employee, Entitlement, ImpactedResource, JobRole, SystemType } from "@/lib/types";

const ent = (system: SystemType, resource: string, permission: string): Entitlement => ({
  system,
  resource,
  permission,
});

const SE_BASE = [
  ent("GOOGLE_WORKSPACE", "Account", "User"),
  ent("GOOGLE_WORKSPACE", "Group eng@", "Member"),
  ent("GOOGLE_WORKSPACE", "Shared Drive Engineering", "Editor"),
  ent("GITHUB", "Org acme", "Member"),
  ent("GITHUB", "Team engineering", "Write"),
];

// Mirrors apps/api/policies/role-access.md.
export const ROLE_BASELINES: Record<string, Entitlement[]> = {
  "Engineering/Software Engineer": [...SE_BASE, ent("JIRA", "Project ENG", "Developer")],
  "Engineering/Tech Lead": [
    ...SE_BASE,
    ent("GITHUB", "Product repos", "Maintain"),
    ent("JIRA", "Project ENG", "Project Admin"),
  ],
  "Finance/Accountant": [
    ent("GOOGLE_WORKSPACE", "Account", "User"),
    ent("GOOGLE_WORKSPACE", "Group finance@", "Member"),
    ent("GOOGLE_WORKSPACE", "Shared Drive Finance", "Editor"),
    ent("JIRA", "Project FIN", "User"),
    ent("ERP", "AP", "Create Vendor Invoice"),
  ],
  "Finance/Finance Manager": [
    ent("GOOGLE_WORKSPACE", "Account", "User"),
    ent("GOOGLE_WORKSPACE", "Group finance@", "Member"),
    ent("GOOGLE_WORKSPACE", "Group managers@", "Member"),
    ent("GOOGLE_WORKSPACE", "Shared Drive Finance", "Manager"),
    ent("JIRA", "Project FIN", "Project Admin"),
    ent("ERP", "AP", "Approve Payment"),
    ent("ERP", "GL", "View Reports"),
  ],
  "HR/HR Specialist": [
    ent("GOOGLE_WORKSPACE", "Account", "User"),
    ent("GOOGLE_WORKSPACE", "Group hr@", "Member"),
    ent("GOOGLE_WORKSPACE", "Shared Drive HR-Confidential", "Editor"),
    ent("JIRA", "Project HR", "User"),
    ent("ERP", "HR", "Employee Record Edit"),
    ent("ERP", "Payroll", "View"),
  ],
  "IT/IT Administrator": [
    ent("GOOGLE_WORKSPACE", "Account", "User"),
    ent("GOOGLE_WORKSPACE", "Admin Console", "User Management Admin"),
    ent("GITHUB", "Org acme", "Owner"),
    ent("JIRA", "JIRA", "Administrator"),
    ent("ERP", "Admin", "User Admin"),
  ],
};

export const JOB_ROLES: JobRole[] = Object.keys(ROLE_BASELINES).map((key) => {
  const [department, title] = key.split("/");
  return { department, title };
});

const emp = (
  id: string,
  full_name: string,
  email: string,
  department: string,
  title: string,
  status: Employee["status"] = "ACTIVE",
): Employee => ({ id, full_name, email, department, title, status });

export const EMPLOYEES: Employee[] = [
  emp("E001", "Nguyễn Văn An", "an.nguyen@acme.vn", "Engineering", "Software Engineer"),
  emp("E002", "Lê Minh Châu", "chau.le@acme.vn", "Finance", "Accountant"),
  emp("E003", "Hoàng Gia Huy", "huy.hoang@acme.vn", "Engineering", "Software Engineer"),
  emp("E004", "Võ Thanh Tùng", "tung.vo@acme.vn", "Engineering", "Tech Lead", "TERMINATED"),
  emp("E005", "Phạm Thu Hà", "ha.pham@acme.vn", "HR", "HR Specialist"),
  // Namesakes, as in the API seed. Two hold another role there: the mock knows fewer roles.
  emp("E006", "Nguyễn Minh Quân", "quan.nguyen@acme.vn", "Engineering", "Software Engineer"),
  emp("E007", "Nguyễn Minh Quân", "quan.nguyen2@acme.vn", "Finance", "Accountant"),
  emp("E008", "Nguyễn Minh Quân", "quan.nguyen3@acme.vn", "HR", "HR Specialist"),
  emp("E009", "Nguyễn Minh Quân", "quan.nguyen4@acme.vn", "Engineering", "Tech Lead"),
  emp("E010", "Nguyễn Minh Quân", "quan.nguyen5@acme.vn", "Engineering", "Software Engineer", "TERMINATED"),
];

/** What each employee actually holds today in the 4 mock systems. */
export const HOLDINGS: Record<string, Entitlement[]> = {
  E001: [], // new hire, nothing provisioned yet
  E002: [...ROLE_BASELINES["Finance/Accountant"]],
  E003: [...ROLE_BASELINES["Engineering/Software Engineer"]],
  // Terminated on 2026-11-28; Google Workspace was suspended but GitHub and Jira were missed.
  E004: [
    ent("GITHUB", "Org acme", "Member"),
    ent("GITHUB", "Product repos", "Maintain"),
    ent("JIRA", "Project ENG", "Project Admin"),
  ],
  // Payroll Run/Edit was granted "temporarily" during year-end closing and never removed.
  E005: [...ROLE_BASELINES["HR/HR Specialist"], ent("ERP", "Payroll", "Run/Edit")],
  E006: [...ROLE_BASELINES["Engineering/Software Engineer"]],
  E007: [...ROLE_BASELINES["Finance/Accountant"]],
  E008: [...ROLE_BASELINES["HR/HR Specialist"]],
  E009: [...ROLE_BASELINES["Engineering/Tech Lead"]],
  E010: [], // terminated and fully revoked
};

const asset = (
  system: SystemType,
  kind: ImpactedResource["kind"],
  name: string,
  detail?: string,
): ImpactedResource => ({ system, kind, name, detail });

/** Resources owned by or assigned to each employee: the raw input for blast radius. */
export const ASSETS: Record<string, ImpactedResource[]> = {
  E002: [
    asset("ERP", "ERP_DOCUMENT", "3 hóa đơn nhà cung cấp đang nháp", "INV-2026-1187, 1192, 1201"),
    asset("JIRA", "TICKET", "FIN-112", "Đối soát công nợ Q4 (In Progress)"),
    asset("GOOGLE_WORKSPACE", "DRIVE", "AP Reconciliation 2026", "Owner, chia sẻ với 6 người"),
  ],
  E003: [
    asset("GITHUB", "REPO", "acme/payments-service", "Admin duy nhất"),
    asset("GITHUB", "PULL_REQUEST", "payments-service#482", "Refactor retry logic, đang chờ review"),
    asset("GITHUB", "PULL_REQUEST", "web-app#1310", "Fix checkout timeout, draft"),
    asset("JIRA", "TICKET", "ENG-2201, ENG-2207, ENG-2215, ENG-2230", "4 ticket chưa Done"),
    asset("GOOGLE_WORKSPACE", "DRIVE", "Payments design docs", "Owner, 14 file"),
    asset("GOOGLE_WORKSPACE", "CALENDAR", "Weekly payments sync", "Organizer, 8 người tham dự"),
  ],
  E004: [
    asset("GITHUB", "REPO", "acme/infra-terraform", "Maintain"),
    asset("JIRA", "TICKET", "ENG-1980", "Vẫn assign dù đã nghỉ"),
  ],
};

export const ALERTS: DriftAlert[] = [
  {
    id: "ALT-01",
    kind: "GHOST_ACCOUNT",
    severity: "HIGH",
    employee: EMPLOYEES[3],
    system: "GITHUB",
    detail: "Đã nghỉ việc từ 28/11/2026 nhưng vẫn là member org acme với quyền Maintain trên repo sản phẩm.",
    detected_at: "2026-12-18T07:00:00.000Z",
    status: "OPEN",
    remediation_request_id: null,
  },
  {
    id: "ALT-02",
    kind: "GHOST_ACCOUNT",
    severity: "HIGH",
    employee: EMPLOYEES[3],
    system: "JIRA",
    detail: "Đã nghỉ việc từ 28/11/2026 nhưng vẫn là Project Admin của ENG.",
    detected_at: "2026-12-18T07:00:00.000Z",
    status: "OPEN",
    remediation_request_id: null,
  },
  {
    id: "ALT-03",
    kind: "EXCESS_ACCESS",
    severity: "CRITICAL",
    employee: EMPLOYEES[4],
    system: "ERP",
    detail: "Có quyền Payroll: Run/Edit ngoài baseline HR Specialist, gây xung đột SOD-002 với HR: Employee Record Edit.",
    detected_at: "2026-12-18T07:00:00.000Z",
    status: "OPEN",
    remediation_request_id: null,
  },
];
