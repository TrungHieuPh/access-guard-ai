// Mock of apps/api/app/services/rule_engine (deterministic) and services/ai (explanation only).
import { entitlementLabel as label, SYSTEM_LABEL } from "@/lib/labels";
import { ROLE_BASELINES } from "@/lib/mock/seed";
import {
  SYSTEMS,
  type AccessRequest,
  type AiExplanation,
  type DiffItem,
  type Entitlement,
  type ImpactedResource,
  type JobRole,
  type Severity,
  type SodViolation,
  type SystemType,
} from "@/lib/types";

const keyOf = (x: Entitlement) => `${x.system}|${x.resource}|${x.permission}`;

function baselineFor(role: JobRole | null): Entitlement[] {
  return role ? (ROLE_BASELINES[`${role.department}/${role.title}`] ?? []) : [];
}

const ACTION_ORDER = { REVOKE: 0, ADD: 1, KEEP: 2 } as const;

export function planDiff(request: AccessRequest, current: Entitlement[]): DiffItem[] {
  const target = request.type === "OFFBOARDING" ? [] : baselineFor(request.to_role);
  const targetKeys = new Set(target.map(keyOf));
  const currentKeys = new Set(current.map(keyOf));
  const oldBaseline = new Set(baselineFor(request.from_role).map(keyOf));
  const handover = request.type === "INTERNAL_TRANSFER" && request.handover_keep_old_access;

  const diff: DiffItem[] = [];
  for (const item of current) {
    if (targetKeys.has(keyOf(item))) diff.push({ ...item, action: "KEEP" });
    else if (handover) diff.push({ ...item, action: "KEEP", note: "Tạm giữ 30 ngày để bàn giao" });
    else
      diff.push({
        ...item,
        action: "REVOKE",
        note: oldBaseline.has(keyOf(item)) || request.type === "OFFBOARDING" ? undefined : "Ngoài baseline (drift)",
      });
  }
  for (const item of target) if (!currentKeys.has(keyOf(item))) diff.push({ ...item, action: "ADD" });

  return diff.sort(
    (a, b) =>
      SYSTEMS.indexOf(a.system) - SYSTEMS.indexOf(b.system) || ACTION_ORDER[a.action] - ACTION_ORDER[b.action],
  );
}

export const entitlementsAfter = (diff: DiffItem[]): Entitlement[] =>
  diff.filter((d) => d.action !== "REVOKE").map(({ system, resource, permission }) => ({ system, resource, permission }));

type Predicate = (x: Entitlement) => boolean;
const is =
  (system: SystemType, resource: string, permission?: string): Predicate =>
  (x) =>
    x.system === system && x.resource === resource && (permission === undefined || x.permission === permission);

interface SodRule {
  id: string;
  severity: Severity;
  title: string;
  a: Predicate;
  b: Predicate;
  risk: string;
  remedy: string;
}

// Mirrors apps/api/policies/sod-rules.md.
const SOD_RULES: SodRule[] = [
  {
    id: "SOD-001",
    severity: "CRITICAL",
    title: "Tạo hóa đơn nhà cung cấp và duyệt thanh toán",
    a: is("ERP", "AP", "Create Vendor Invoice"),
    b: is("ERP", "AP", "Approve Payment"),
    risk: "Một người có thể tự tạo hóa đơn giả rồi tự duyệt chi tiền mà không ai khác kiểm soát: kịch bản gian lận thanh toán kinh điển.",
    remedy: "Không giữ quyền Create Vendor Invoice khi nhận Approve Payment. Bàn giao các hóa đơn đang nháp cho một Accountant khác trước ngày hiệu lực.",
  },
  {
    id: "SOD-002",
    severity: "CRITICAL",
    title: "Sửa hồ sơ nhân sự và chạy lương",
    a: is("ERP", "HR", "Employee Record Edit"),
    b: is("ERP", "Payroll", "Run/Edit"),
    risk: "Có thể tạo nhân viên ma hoặc sửa mức lương rồi tự chạy bảng lương.",
    remedy: "Thu hồi Payroll: Run/Edit; việc chạy lương thuộc bộ phận Finance.",
  },
  {
    id: "SOD-003",
    severity: "HIGH",
    title: "Viết code và tự duyệt lên production",
    a: is("GITHUB", "Team engineering", "Write"),
    b: is("GITHUB", "Branch protection", "Bypass"),
    risk: "Code chưa được người khác review có thể đi thẳng lên production.",
    remedy: "Bỏ quyền bypass branch protection; yêu cầu tối thiểu 1 reviewer khác.",
  },
  {
    id: "SOD-004",
    severity: "CRITICAL",
    title: "Quản trị người dùng ERP và quyền nghiệp vụ tài chính",
    a: is("ERP", "Admin", "User Admin"),
    b: (x) => x.system === "ERP" && (x.resource === "AP" || x.resource === "GL") && x.permission !== "View Reports",
    risk: "Người quản trị có thể tự cấp thêm quyền tài chính cho mình rồi giao dịch.",
    remedy: "Tách quyền User Admin và quyền nghiệp vụ tài chính cho hai người khác nhau.",
  },
  {
    id: "SOD-005",
    severity: "MEDIUM",
    title: "Quản trị Workspace và dữ liệu HR mật",
    a: is("GOOGLE_WORKSPACE", "Admin Console", "Super Admin"),
    b: is("GOOGLE_WORKSPACE", "Shared Drive HR-Confidential"),
    risk: "Tập trung quá nhiều quyền truy cập dữ liệu cá nhân nhạy cảm vào một người.",
    remedy: "Cung cấp lý do nghiệp vụ hoặc bỏ một trong hai quyền.",
  },
];

export function checkSod(entitlements: Entitlement[]): SodViolation[] {
  return SOD_RULES.flatMap((rule) => {
    const a = entitlements.find(rule.a);
    const b = entitlements.find((x) => x !== a && rule.b(x));
    return a && b ? [{ rule_id: rule.id, severity: rule.severity, title: rule.title, conflicting: [a, b] }] : [];
  });
}

export function blastRadius(diff: DiffItem[], assets: ImpactedResource[]): ImpactedResource[] {
  const revokedSystems = new Set(diff.filter((d) => d.action === "REVOKE").map((d) => d.system));
  return assets.filter((a) => revokedSystems.has(a.system));
}

const HANDOVER_STEP: Record<ImpactedResource["kind"], string> = {
  REPO: "Chuyển quyền admin repo",
  PULL_REQUEST: "Gán lại hoặc đóng PR",
  TICKET: "Gán lại ticket",
  DRIVE: "Chuyển quyền sở hữu Drive",
  CALENDAR: "Chuyển organizer lịch họp",
  ERP_DOCUMENT: "Chuyển chứng từ cho người thay thế",
};

/** Stand-in for the LangGraph risk explainer. It only explains; the rule engine decides. */
export function explainRisk(
  request: AccessRequest,
  violations: SodViolation[],
  impact: ImpactedResource[],
): AiExplanation | null {
  if (violations.length === 0 && impact.length === 0) return null;

  const name = request.employee.full_name;
  const parts: string[] = [];
  const recommendations: string[] = [];
  const citations: string[] = [];

  for (const v of violations) {
    const rule = SOD_RULES.find((r) => r.id === v.rule_id)!;
    const [a, b] = v.conflicting;
    const why =
      request.handover_keep_old_access && request.type === "INTERNAL_TRANSFER"
        ? " Xung đột phát sinh vì yêu cầu chọn giữ quyền vai trò cũ trong thời gian bàn giao."
        : "";
    parts.push(
      `${v.rule_id} (${v.severity}): sau khi thực thi, ${name} sẽ đồng thời có "${label(a)}" và "${label(b)}". ${rule.risk}${why}`,
    );
    recommendations.push(rule.remedy);
    citations.push(`sod-rules.md § ${v.rule_id}`);
  }

  if (impact.length > 0) {
    parts.push(
      `Việc thu hồi ảnh hưởng ${impact.length} tài nguyên đang do ${name} sở hữu hoặc phụ trách; cần bàn giao trước khi khóa tài khoản để tránh gián đoạn.`,
    );
    for (const item of impact) recommendations.push(`${HANDOVER_STEP[item.kind]}: ${item.name} (${SYSTEM_LABEL[item.system]}).`);
    citations.push("offboarding-checklist.md § 2. Blast Radius");
  }

  return { summary: parts.join("\n\n"), recommendations, citations };
}
