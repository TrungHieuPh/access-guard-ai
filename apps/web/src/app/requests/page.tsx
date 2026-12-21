"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Plus } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useMemo } from "react";

import { columnHelper, DataTable } from "@/components/data-table";
import { PageHeader } from "@/components/page-header";
import { QueryState } from "@/components/query-state";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatJobRole } from "@/lib/labels";
import type { AccessRequest } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";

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

const col = columnHelper<AccessRequest>();

function useRequestColumns() {
  const t = useTranslations("requests.columns");
  const typeLabel = useTranslations("requestType");
  const formatDateTime = useFormatDateTime();
  return useMemo(
    () =>
      col.columns([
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
        col.accessor("status", { header: t("status"), cell: (info) => <StatusBadge status={info.getValue()} /> }),
        col.accessor("created_at", {
          header: t("createdAt"),
          cell: (info) => <span className="tabular-nums">{formatDateTime(info.getValue())}</span>,
        }),
      ]),
    [t, typeLabel, formatDateTime],
  );
}

export default function RequestsPage() {
  const t = useTranslations("requests");
  const columns = useRequestColumns();
  const { data, isPending, error } = useQuery({ queryKey: ["requests"], queryFn: api.listRequests });

  return (
    <>
      <PageHeader title={t("title")} description={t("description")} actions={<CreateRequestButton />} />
      <QueryState isPending={isPending} error={error} />
      {data && (
        <DataTable
          columns={columns}
          data={data}
          empty={{ title: t("emptyTitle"), description: t("emptyDescription"), action: <CreateRequestButton /> }}
        />
      )}
    </>
  );
}
