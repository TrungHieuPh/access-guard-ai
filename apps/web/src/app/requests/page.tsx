"use client";

import { ArrowRight, Plus } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useMemo } from "react";

import { columnHelper, DataTable } from "@/components/data-table";
import { PageHeader } from "@/components/page-header";
import { BatchApproval, hasSodConflict, SelectPage, SelectRequest } from "@/components/requests/batch-approval";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatJobRole } from "@/lib/labels";
import { useSession } from "@/lib/session";
import type { AccessRequest } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";
import { usePagedList } from "@/lib/use-paged-list";

function CreateRequestButton() {
  const t = useTranslations("requests");
  return (
    <Button asChild>
      <Link href="/requests/new">
        <Plus data-icon="inline-start" />
        {t("create")}
      </Link>
    </Button>
  );
}

/** Those with a conflict are left out of the shared approval, so the list says which ones they are. */
function RequestState({ request }: { request: AccessRequest }) {
  const t = useTranslations("requests");
  return (
    <span className="flex flex-wrap gap-1.5">
      <StatusBadge status={request.status} />
      {request.status === "PENDING_HITL" && hasSodConflict(request) && <Badge variant="destructive">{t("sodConflict")}</Badge>}
    </span>
  );
}

const col = columnHelper<AccessRequest>();
const SELECT_COLUMN = col.display({
  id: "select",
  header: () => <SelectPage />,
  cell: ({ row }) => <SelectRequest request={row.original} />,
});

function useRequestColumns(isAdmin: boolean) {
  const t = useTranslations("requests.columns");
  const typeLabel = useTranslations("requestType");
  const formatDateTime = useFormatDateTime();
  return useMemo(
    () =>
      col.columns([
        ...(isAdmin ? [SELECT_COLUMN] : []),
        col.accessor("id", {
          header: t("id"),
          cell: (info) => (
            <Button variant="link" className="h-auto p-0" asChild>
              <Link href={`/requests/${info.getValue()}`}>{info.getValue()}</Link>
            </Button>
          ),
        }),
        col.accessor("type", { header: t("type"), cell: (info) => typeLabel(info.getValue()) }),
        col.accessor((request) => request.employee.full_name, {
          id: "employee",
          header: t("employee"),
          cell: (info) => (
            <div className="flex flex-col">
              <span className="font-medium">{info.getValue()}</span>
              <span className="text-muted-foreground">{info.row.original.employee.email}</span>
            </div>
          ),
        }),
        col.display({
          id: "role_change",
          header: t("roleChange"),
          cell: ({ row }) => (
            <span className="flex min-w-48 flex-wrap items-center gap-x-1.5 whitespace-normal">
              {formatJobRole(row.original.from_role)}
              <ArrowRight className="size-3.5 text-muted-foreground" aria-label={t("roleChangeArrow")} />
              {formatJobRole(row.original.to_role)}
            </span>
          ),
        }),
        col.accessor("status", { header: t("status"), cell: (info) => <RequestState request={info.row.original} /> }),
        col.accessor("created_at", {
          header: t("createdAt"),
          cell: (info) => <span className="tabular-nums">{formatDateTime(info.getValue())}</span>,
        }),
      ]),
    [t, typeLabel, formatDateTime, isAdmin],
  );
}

export default function RequestsPage() {
  const t = useTranslations("requests");
  const isAdmin = useSession()?.role === "IT_ADMIN";
  const columns = useRequestColumns(isAdmin);
  const list = usePagedList({ queryKey: "requests", fetchPage: api.listRequests });

  const table = (
    <DataTable
      columns={columns}
      list={list}
      searchPlaceholder={t("search")}
      empty={{ title: t("emptyTitle"), description: t("emptyDescription"), action: <CreateRequestButton /> }}
    />
  );

  return (
    <>
      <PageHeader title={t("title")} description={t("description")} actions={<CreateRequestButton />} />
      {isAdmin ? <BatchApproval pageRequests={list.page?.items ?? []}>{table}</BatchApproval> : table}
    </>
  );
}
