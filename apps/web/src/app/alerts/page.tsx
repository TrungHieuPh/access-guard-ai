"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ClipboardList, Ghost, Radar, ShieldAlert, ShieldCheck, Zap } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";

import { EmptyScreen } from "@/components/empty-screen";
import { PageHeader } from "@/components/page-header";
import { PagedListFrame } from "@/components/paged-list-frame";
import { ErrorAlert } from "@/components/query-state";
import { SeverityBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemMedia, ItemTitle } from "@/components/ui/item";
import { Spinner } from "@/components/ui/spinner";
import { api, isNotFoundError } from "@/lib/api";
import { formatJobRole, SYSTEM_LABEL } from "@/lib/labels";
import type { DriftAlert, DriftAlertPage } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";
import { usePagedList } from "@/lib/use-paged-list";

const ALERT_KIND_ICON = {
  GHOST_ACCOUNT: Ghost,
  EXCESS_ACCESS: ShieldAlert,
} as const;

const QUERY_KEYS_TO_REFRESH = ["alerts", "requests", "audit-logs"];

export default function AlertsPage() {
  const t = useTranslations("alerts");
  const router = useRouter();
  const queryClient = useQueryClient();
  const list = usePagedList({ queryKey: "alerts", fetchPage: api.listAlerts });

  const remediate = useMutation({
    mutationFn: api.remediateAlert,
    onSuccess: (request) => {
      for (const key of QUERY_KEYS_TO_REFRESH) queryClient.invalidateQueries({ queryKey: [key] });
      router.push(`/requests/${request.id}`);
    },
  });

  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />
      {remediate.error && <ErrorAlert title={t("remediateFailed")} error={remediate.error} />}
      {list.page && !list.isEmpty && <AlertSummary summary={list.page.summary} />}
      {isNotFoundError(list.error) ? (
        <ScanUnavailable />
      ) : (
        <PagedListFrame
          list={list}
          searchPlaceholder={t("search")}
          empty={{ icon: ShieldCheck, title: t("emptyTitle"), description: t("emptyDescription") }}
        >
          {(page) => (
            <ItemGroup className="gap-2">
              {page.items.map((alert) => (
                <AlertItem
                  key={alert.id}
                  alert={alert}
                  isRemediating={remediate.isPending && remediate.variables === alert.id}
                  isDisabled={remediate.isPending}
                  onRemediate={() => remediate.mutate(alert.id)}
                />
              ))}
            </ItemGroup>
          )}
        </PagedListFrame>
      )}
    </>
  );
}

/** The scan endpoint may not be deployed yet: that is "no data", any other failure is an error. */
function ScanUnavailable() {
  const t = useTranslations("alerts");
  return (
    <EmptyScreen
      icon={Radar}
      title={t("unavailableTitle")}
      description={t("unavailableDescription")}
      action={
        <Button variant="outline" asChild>
          <Link href="/requests">
            <ClipboardList data-icon="inline-start" />
            {t("viewRequests")}
          </Link>
        </Button>
      }
    />
  );
}

function AlertSummary({ summary }: { summary: DriftAlertPage["summary"] }) {
  const t = useTranslations("alerts.summary");
  const figures = [
    { label: t("openGhost"), value: summary.open_ghost_accounts },
    { label: t("openDrift"), value: summary.open_excess_access },
    { label: t("critical"), value: summary.open_critical },
  ];

  return (
    <dl className="flex flex-wrap gap-x-10 gap-y-4 border-y py-4">
      {figures.map((figure) => (
        <div key={figure.label} className="flex flex-col">
          <dd className="text-2xl font-semibold tabular-nums">{figure.value}</dd>
          <dt className="text-xs text-muted-foreground">{figure.label}</dt>
        </div>
      ))}
    </dl>
  );
}

interface AlertItemProps {
  alert: DriftAlert;
  isRemediating: boolean;
  isDisabled: boolean;
  onRemediate: () => void;
}

function AlertItem({ alert, isRemediating, isDisabled, onRemediate }: AlertItemProps) {
  const t = useTranslations("alerts");
  const formatDateTime = useFormatDateTime();
  const Icon = ALERT_KIND_ICON[alert.kind];
  const role = formatJobRole(alert.employee);
  const isTerminated = alert.employee.status === "TERMINATED";

  return (
    <Item variant="outline">
      <ItemMedia variant="icon">
        <Icon />
      </ItemMedia>
      <ItemContent>
        <ItemTitle className="flex-wrap">
          {t("itemTitle", { kind: t(`kind.${alert.kind}`), name: alert.employee.full_name })}
          <SeverityBadge severity={alert.severity} />
          <Badge variant="outline">{SYSTEM_LABEL[alert.system]}</Badge>
        </ItemTitle>
        <ItemDescription>{alert.detail}</ItemDescription>
        <ItemDescription>
          {isTerminated ? t("employeeTerminated", { role }) : t("employeeActive", { role })}{" "}
          {t("detectedAt", { at: formatDateTime(alert.detected_at) })}
        </ItemDescription>
      </ItemContent>
      <ItemActions>
        <AlertItemAction alert={alert} isRemediating={isRemediating} isDisabled={isDisabled} onRemediate={onRemediate} />
      </ItemActions>
    </Item>
  );
}

function AlertItemAction({ alert, isRemediating, isDisabled, onRemediate }: AlertItemProps) {
  const t = useTranslations("alerts");
  if (alert.status === "RESOLVED") return <Badge variant="success">{t("resolved")}</Badge>;

  if (alert.remediation_request_id) {
    return (
      <Button variant="outline" size="sm" asChild>
        <Link href={`/requests/${alert.remediation_request_id}`}>{t("viewRequest", { id: alert.remediation_request_id })}</Link>
      </Button>
    );
  }

  return (
    <Button size="sm" disabled={isDisabled} onClick={onRemediate}>
      {isRemediating ? <Spinner data-icon="inline-start" /> : <Zap data-icon="inline-start" />}
      {t("remediate")}
    </Button>
  );
}
