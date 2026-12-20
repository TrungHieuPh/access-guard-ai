"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardList, Ghost, Radar, ShieldAlert, ShieldCheck, Zap } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { EmptyScreen } from "@/components/empty-screen";
import { PageHeader } from "@/components/page-header";
import { ErrorAlert, LoadingRows } from "@/components/query-state";
import { SeverityBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemMedia, ItemTitle } from "@/components/ui/item";
import { Spinner } from "@/components/ui/spinner";
import { api, isNotFoundError } from "@/lib/api";
import { formatDateTime, SYSTEM_LABEL } from "@/lib/labels";
import type { DriftAlert } from "@/lib/types";

const ALERT_KIND = {
  GHOST_ACCOUNT: { label: "Ghost account", icon: Ghost },
  EXCESS_ACCESS: { label: "Access drift", icon: ShieldAlert },
} as const;

const QUERY_KEYS_TO_REFRESH = ["alerts", "requests", "audit-logs"];

export default function AlertsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { data: alerts, isPending, error } = useQuery({ queryKey: ["alerts"], queryFn: api.listAlerts });

  const remediate = useMutation({
    mutationFn: api.remediateAlert,
    onSuccess: (request) => {
      for (const key of QUERY_KEYS_TO_REFRESH) queryClient.invalidateQueries({ queryKey: [key] });
      router.push(`/requests/${request.id}`);
    },
  });

  return (
    <>
      <PageHeader
        title="Ghost account và access drift"
        description="Rule Engine so sánh dữ liệu HR với quyền thực tế trên Google Workspace, GitHub, Jira, ERP."
      />
      {isPending && <LoadingRows />}
      {error && <AlertsUnavailable error={error} />}
      {remediate.error && <ErrorAlert title="Không tạo được yêu cầu thu hồi" error={remediate.error} />}
      {alerts && alerts.length > 0 && <AlertSummary alerts={alerts} />}
      {alerts && alerts.length > 0 && (
        <ItemGroup className="gap-2">
          {alerts.map((alert) => (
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
      {alerts?.length === 0 && (
        <EmptyScreen
          icon={ShieldCheck}
          title="Không có cảnh báo"
          description="Quyền thực tế đang khớp với dữ liệu HR và baseline của từng vai trò."
        />
      )}
    </>
  );
}

/** The scan endpoint may not be deployed yet: that is "no data", any other failure is an error. */
function AlertsUnavailable({ error }: { error: unknown }) {
  if (!isNotFoundError(error)) return <ErrorAlert error={error} />;

  return (
    <EmptyScreen
      icon={Radar}
      title="Chưa có dữ liệu quét"
      description="Tính năng quét ghost account và access drift chưa được bật trên API. Khi có kết quả quét, cảnh báo sẽ hiện ở đây."
      action={
        <Button variant="outline" asChild>
          <Link href="/requests">
            <ClipboardList data-icon="inline-start" />
            Xem yêu cầu cấp quyền
          </Link>
        </Button>
      }
    />
  );
}

function AlertSummary({ alerts }: { alerts: DriftAlert[] }) {
  const openAlerts = alerts.filter((alert) => alert.status !== "RESOLVED");
  const figures = [
    { label: "Ghost account đang mở", value: openAlerts.filter((alert) => alert.kind === "GHOST_ACCOUNT").length },
    { label: "Access drift đang mở", value: openAlerts.filter((alert) => alert.kind === "EXCESS_ACCESS").length },
    { label: "Mức CRITICAL", value: openAlerts.filter((alert) => alert.severity === "CRITICAL").length },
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

function AlertItem({
  alert,
  isRemediating,
  isDisabled,
  onRemediate,
}: {
  alert: DriftAlert;
  isRemediating: boolean;
  isDisabled: boolean;
  onRemediate: () => void;
}) {
  const kind = ALERT_KIND[alert.kind];
  const Icon = kind.icon;
  const employeeRole = `${alert.employee.department} / ${alert.employee.title}`;

  return (
    <Item variant="outline">
      <ItemMedia variant="icon">
        <Icon />
      </ItemMedia>
      <ItemContent>
        <ItemTitle className="flex-wrap">
          {kind.label}: {alert.employee.full_name}
          <SeverityBadge severity={alert.severity} />
          <Badge variant="outline">{SYSTEM_LABEL[alert.system]}</Badge>
        </ItemTitle>
        <ItemDescription>{alert.detail}</ItemDescription>
        <ItemDescription>
          {alert.employee.status === "TERMINATED" ? `${employeeRole}, đã nghỉ việc.` : `${employeeRole}.`} Phát hiện lúc{" "}
          {formatDateTime(alert.detected_at)}.
        </ItemDescription>
      </ItemContent>
      <ItemActions>
        <AlertItemAction alert={alert} isRemediating={isRemediating} isDisabled={isDisabled} onRemediate={onRemediate} />
      </ItemActions>
    </Item>
  );
}

function AlertItemAction({
  alert,
  isRemediating,
  isDisabled,
  onRemediate,
}: {
  alert: DriftAlert;
  isRemediating: boolean;
  isDisabled: boolean;
  onRemediate: () => void;
}) {
  if (alert.status === "RESOLVED") return <Badge variant="success">Đã xử lý</Badge>;

  if (alert.remediation_request_id) {
    return (
      <Button variant="outline" size="sm" asChild>
        <Link href={`/requests/${alert.remediation_request_id}`}>Xem {alert.remediation_request_id}</Link>
      </Button>
    );
  }

  return (
    <Button size="sm" disabled={isDisabled} onClick={onRemediate}>
      {isRemediating ? <Spinner data-icon="inline-start" /> : <Zap data-icon="inline-start" />}
      Tạo yêu cầu thu hồi
    </Button>
  );
}
