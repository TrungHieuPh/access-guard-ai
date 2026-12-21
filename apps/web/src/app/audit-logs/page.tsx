"use client";

import { useQuery } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useMemo } from "react";

import { columnHelper, DataTable } from "@/components/data-table";
import { PageHeader } from "@/components/page-header";
import { QueryState } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { api } from "@/lib/api";
import { NO_VALUE } from "@/lib/labels";
import type { AuditLog } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";

const HASH_PREVIEW_LENGTH = 12;

function HashCell({ log }: { log: AuditLog }) {
  const t = useTranslations("auditLogs");
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant="ghost" size="xs" className="text-muted-foreground">
          {log.hash.slice(0, HASH_PREVIEW_LENGTH)}…
        </Button>
      </TooltipTrigger>
      <TooltipContent>{t("previousHash", { hash: log.prev_hash.slice(0, HASH_PREVIEW_LENGTH) })}</TooltipContent>
    </Tooltip>
  );
}

const col = columnHelper<AuditLog>();

function useAuditLogColumns() {
  const t = useTranslations("auditLogs.columns");
  const formatDateTime = useFormatDateTime();
  return useMemo(
    () =>
      col.columns([
        col.accessor("at", {
          header: t("at"),
          cell: (info) => <span className="tabular-nums">{formatDateTime(info.getValue())}</span>,
        }),
        col.accessor("actor", {
          header: t("actor"),
          cell: (info) => (
            <div className="flex flex-col">
              <span>{info.getValue()}</span>
              <span className="text-muted-foreground">{info.row.original.actor_role}</span>
            </div>
          ),
        }),
        col.accessor("action", { header: t("action"), cell: (info) => <span className="font-semibold">{info.getValue()}</span> }),
        col.accessor("request_id", {
          header: t("request"),
          cell: (info) => {
            const requestId = info.getValue();
            if (!requestId) return NO_VALUE;
            return (
              <Button variant="link" className="h-auto p-0" asChild>
                <Link href={`/requests/${requestId}`}>{requestId}</Link>
              </Button>
            );
          },
        }),
        col.accessor("detail", {
          header: t("detail"),
          cell: (info) => <span className="block max-w-md whitespace-normal">{info.getValue()}</span>,
        }),
        col.display({ id: "hash", header: t("hash"), cell: ({ row }) => <HashCell log={row.original} /> }),
      ]),
    [t, formatDateTime],
  );
}

export default function AuditLogsPage() {
  const t = useTranslations("auditLogs");
  const columns = useAuditLogColumns();
  const { data, isPending, error } = useQuery({ queryKey: ["audit-logs"], queryFn: api.listAuditLogs });

  return (
    <>
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          <Badge variant="outline">
            <Lock data-icon="inline-start" />
            {t("readOnly")}
          </Badge>
        }
      />
      <QueryState isPending={isPending} error={error} />
      {data && (
        <DataTable
          columns={columns}
          data={data}
          empty={{ title: t("emptyTitle"), description: t("emptyDescription") }}
        />
      )}
    </>
  );
}
