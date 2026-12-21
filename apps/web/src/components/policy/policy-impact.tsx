"use client";

import { useQuery } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { QueryState } from "@/components/query-state";
import { SeverityBadge } from "@/components/status-badge";
import { api } from "@/lib/api";
import { formatJobRole, SYSTEM_LABEL } from "@/lib/labels";
import type { PolicyFinding, PolicyImpact as Impact, PolicyVersionRef, PolicyViolation, Severity } from "@/lib/types";

export const usePolicyImpact = ({ number, revision }: PolicyVersionRef) =>
  useQuery({
    // The revision is part of the key, so an approver never reads the impact of an older text.
    queryKey: ["policy-impact", number, revision],
    queryFn: () => api.previewPolicyImpact(number),
  });

function ImpactRow({ severity, children }: { severity: Severity; children: ReactNode }) {
  return (
    <li className="flex items-start gap-2">
      <SeverityBadge severity={severity} />
      <span className="min-w-0 break-words">{children}</span>
    </li>
  );
}

function ImpactGroup({ title, count, children }: { title: string; count: number; children: ReactNode }) {
  if (count === 0) return null;
  return (
    <section className="flex flex-col gap-2">
      <h4 className="font-semibold">{title}</h4>
      <ul className="flex flex-col gap-2">{children}</ul>
    </section>
  );
}

const violationRow = ({ employee_id, employee_name, rule_id, severity, title }: PolicyViolation) => (
  <ImpactRow key={`${employee_id}-${rule_id}`} severity={severity}>
    {employee_name}, <span className="font-mono text-xs">{rule_id}</span> {title}
  </ImpactRow>
);

const findingRow = ({ employee_id, employee_name, system, severity, kind, detail }: PolicyFinding) => (
  <ImpactRow key={`${employee_id}-${system}-${kind}`} severity={severity}>
    {employee_name}, {SYSTEM_LABEL[system]}: {detail}
  </ImpactRow>
);

function ImpactDetails({ impact }: { impact: Impact }) {
  const t = useTranslations("accessPolicy.impact");
  const affectedPeople = new Set(impact.new_violations.map((violation) => violation.employee_id)).size;
  const hasImpact = Object.values(impact).some((group) => Array.isArray(group) && group.length > 0);
  if (!hasImpact) return <p className="text-muted-foreground">{t("none")}</p>;

  return (
    <>
      {affectedPeople > 0 && <p className="font-semibold text-destructive">{t("newViolators", { count: affectedPeople })}</p>}
      <ImpactGroup title={t("baselineConflicts")} count={impact.baseline_conflicts.length}>
        {impact.baseline_conflicts.map(({ job_role, rule_id, severity }) => (
          <ImpactRow key={`${formatJobRole(job_role)}-${rule_id}`} severity={severity}>
            {formatJobRole(job_role)}, <span className="font-mono text-xs">{rule_id}</span>
          </ImpactRow>
        ))}
      </ImpactGroup>
      <ImpactGroup title={t("newViolations")} count={impact.new_violations.length}>
        {impact.new_violations.map(violationRow)}
      </ImpactGroup>
      <ImpactGroup title={t("newFindings")} count={impact.new_findings.length}>
        {impact.new_findings.map(findingRow)}
      </ImpactGroup>
      <ImpactGroup title={t("changedFindings")} count={impact.changed_findings.length}>
        {impact.changed_findings.map(findingRow)}
      </ImpactGroup>
      <ImpactGroup title={t("resolvedViolations")} count={impact.resolved_violations.length}>
        {impact.resolved_violations.map(violationRow)}
      </ImpactGroup>
      <ImpactGroup title={t("resolvedFindings")} count={impact.resolved_findings.length}>
        {impact.resolved_findings.map(findingRow)}
      </ImpactGroup>
    </>
  );
}

/** What approving the version would do to people, computed by the Rule Engine on what they hold right now. */
export function PolicyImpact({ version }: { version: PolicyVersionRef }) {
  const { data: impact, isPending, error } = usePolicyImpact(version);
  return (
    <div className="flex flex-col gap-5 text-sm">
      <QueryState isPending={isPending} error={error} />
      {impact && <ImpactDetails impact={impact} />}
    </div>
  );
}
