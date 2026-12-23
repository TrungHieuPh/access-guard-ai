import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { DiffSummary } from "@/components/dry-run/diff-table";
import { SeverityBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { formatJobRole, SYSTEM_LABEL } from "@/lib/labels";
import {
  SYSTEMS,
  type AgentStep,
  type CreateRequestInput,
  type DryRunResult,
  type EmployeeAccess,
  type EmployeeSummary,
  type Entitlement,
  type JobRoleOption,
} from "@/lib/types";

/** Names of the people seen during the run: tools are called with employee IDs, readers know names. */
export type EmployeeNames = ReadonlyMap<string, string>;

function Labelled({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="min-w-0 break-words">{children}</dd>
    </div>
  );
}

const Details = ({ children }: { children: ReactNode }) => <dl className="flex min-w-0 flex-col gap-3 text-sm">{children}</dl>;

function FoundEmployees({ query, employees }: { query: string; employees: EmployeeSummary[] }) {
  const t = useTranslations("agentStep");
  return (
    <Details>
      <Labelled label={t("searchedFor")}>{query}</Labelled>
      <Labelled label={t("foundEmployees", { count: employees.length })}>
        {employees.length === 0 && t("noEmployee")}
        <ul className="flex flex-col divide-y">
          {employees.map((employee) => (
            <li key={employee.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-1.5">
              <span className="font-medium">{employee.full_name}</span>
              <span className="text-muted-foreground">{employee.id}</span>
              <span className="text-muted-foreground">{formatJobRole(employee)}</span>
              {employee.status === "TERMINATED" && <Badge variant="warning">{t("terminated")}</Badge>}
            </li>
          ))}
        </ul>
      </Labelled>
    </Details>
  );
}

function JobRoles({ roles }: { roles: JobRoleOption[] }) {
  const departments = [...new Set(roles.map((role) => role.department))];
  return (
    <Details>
      {departments.map((department) => (
        <Labelled key={department} label={department}>
          {roles
            .filter((role) => role.department === department)
            .map((role) => role.title)
            .join(", ")}
        </Labelled>
      ))}
    </Details>
  );
}

function Simulation({ change, result, names }: { change: CreateRequestInput; result: DryRunResult; names: EmployeeNames }) {
  const t = useTranslations("agentStep");
  const typeLabel = useTranslations("requestType");
  return (
    <Details>
      <Labelled label={t("triedChange")}>
        {typeLabel(change.type)}: {names.get(change.employee_id) ?? change.employee_id}
        {change.to_role && ` → ${formatJobRole(change.to_role)}`}
      </Labelled>
      {change.type === "INTERNAL_TRANSFER" && (
        <Labelled label={t("oldAccess")}>{change.handover_keep_old_access ? t("oldAccessKept") : t("oldAccessRevoked")}</Labelled>
      )}
      <Labelled label={t("permissionChanges")}>
        <DiffSummary diff={result.diff} />
      </Labelled>
      <Labelled label={t("sodConflicts")}>
        {result.sod_violations.length === 0 && t("noConflict")}
        <ul className="flex flex-col gap-1">
          {result.sod_violations.map((violation) => (
            <li key={violation.rule_id} className="flex flex-wrap items-center gap-2">
              <span className="font-medium">{violation.rule_id}</span>
              <SeverityBadge severity={violation.severity} />
              {violation.title}
            </li>
          ))}
        </ul>
      </Labelled>
    </Details>
  );
}

function PermissionList({ permissions }: { permissions: Entitlement[] }) {
  const t = useTranslations("agentStep");
  if (permissions.length === 0) return <Labelled label={t("permissions")}>{t("noPermission")}</Labelled>;
  return SYSTEMS.map((system) => {
    const items = permissions.filter((item) => item.system === system);
    if (items.length === 0) return null;
    return (
      <Labelled key={system} label={SYSTEM_LABEL[system]}>
        <ul>
          {items.map((item) => (
            <li key={`${item.resource}|${item.permission}`}>
              {item.resource}: {item.permission}
            </li>
          ))}
        </ul>
      </Labelled>
    );
  });
}

function CurrentAccess({ access, names }: { access: EmployeeAccess; names: EmployeeNames }) {
  const t = useTranslations("agentStep");
  return (
    <Details>
      <Labelled label={t("employee")}>{names.get(access.employee_id) ?? access.employee_id}</Labelled>
      <PermissionList permissions={access.permissions} />
      {access.owned_assets.length > 0 && <Labelled label={t("ownedAssets")}>{access.owned_assets.join(", ")}</Labelled>}
    </Details>
  );
}

/** What one tool call looked for and found, in words. The shape of the result depends on the tool. */
export function StepDetail({ step, names }: { step: AgentStep; names: EmployeeNames }) {
  const t = useTranslations("agentStep");
  if (!step.is_successful) {
    return (
      <Details>
        <Labelled label={t("error")}>{step.output}</Labelled>
      </Details>
    );
  }
  switch (step.tool) {
    case "find_employee":
      return <FoundEmployees query={step.arguments.query} employees={step.output} />;
    case "list_job_roles":
      return <JobRoles roles={step.output} />;
    case "simulate_change":
      return <Simulation change={step.arguments} result={step.output} names={names} />;
    case "get_employee_access":
      return <CurrentAccess access={step.output} names={names} />;
    case "get_role_baseline":
      return (
        <Details>
          <Labelled label={t("role")}>{formatJobRole(step.arguments)}</Labelled>
          <PermissionList permissions={step.output} />
        </Details>
      );
    case "read_policy":
      return (
        <Details>
          <Labelled label={t("document")}>{step.arguments.document}</Labelled>
          <Labelled label={t("content")}>
            <div className="max-h-64 overflow-auto whitespace-pre-wrap">{step.output}</div>
          </Labelled>
        </Details>
      );
    case "search_policy":
      return (
        <Details>
          <Labelled label={t("query")}>{step.arguments.query}</Labelled>
          {step.output.length === 0 ? (
            <p className="text-muted-foreground">{t("noPassage")}</p>
          ) : (
            step.output.map((passage) => (
              <Labelled
                key={`${passage.document}-${passage.heading}`}
                label={`${passage.document} · ${passage.heading}`}
              >
                <div className="max-h-40 overflow-auto whitespace-pre-wrap">{passage.content}</div>
              </Labelled>
            ))
          )}
        </Details>
      );
  }
}
