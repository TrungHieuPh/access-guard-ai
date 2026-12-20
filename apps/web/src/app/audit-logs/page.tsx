"use client";

import { useQuery } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import Link from "next/link";

import { columnHelper, DataTable } from "@/components/data-table";
import { PageHeader } from "@/components/page-header";
import { QueryState } from "@/components/query-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { api } from "@/lib/api";
import { formatDateTime, NO_VALUE } from "@/lib/labels";
import type { AuditLog } from "@/lib/types";

const HASH_PREVIEW_LENGTH = 12;

function HashCell({ log }: { log: AuditLog }) {
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button variant="ghost" size="xs" className="text-muted-foreground">
          {log.hash.slice(0, HASH_PREVIEW_LENGTH)}…
        </Button>
      </TooltipTrigger>
      <TooltipContent>Hash bản ghi trước: {log.prev_hash.slice(0, HASH_PREVIEW_LENGTH)}…</TooltipContent>
    </Tooltip>
  );
}

const col = columnHelper<AuditLog>();
const columns = col.columns([
  col.accessor("at", {
    header: "Thời điểm",
    cell: (info) => <span className="tabular-nums">{formatDateTime(info.getValue())}</span>,
  }),
  col.accessor("actor", {
    header: "Người thực hiện",
    cell: (info) => (
      <div className="flex flex-col">
        <span>{info.getValue()}</span>
        <span className="text-muted-foreground">{info.row.original.actor_role}</span>
      </div>
    ),
  }),
  col.accessor("action", { header: "Hành động", cell: (info) => <span className="font-semibold">{info.getValue()}</span> }),
  col.accessor("request_id", {
    header: "Yêu cầu",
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
    header: "Chi tiết",
    cell: (info) => <span className="block max-w-md whitespace-normal">{info.getValue()}</span>,
  }),
  col.display({ id: "hash", header: "Hash", cell: ({ row }) => <HashCell log={row.original} /> }),
]);

export default function AuditLogsPage() {
  const { data, isPending, error } = useQuery({ queryKey: ["audit-logs"], queryFn: api.listAuditLogs });

  return (
    <>
      <PageHeader
        title="Audit log"
        description="Chỉ ghi thêm. Mỗi bản ghi chứa hash của bản ghi trước, sửa một dòng sẽ làm gãy chuỗi."
        actions={
          <Badge variant="outline">
            <Lock data-icon="inline-start" />
            Chỉ đọc
          </Badge>
        }
      />
      <QueryState isPending={isPending} error={error} />
      {data && (
        <DataTable
          columns={columns}
          data={data}
          empty={{
            title: "Chưa có bản ghi",
            description: "Mỗi thao tác dry-run, duyệt, thực thi hay rollback sẽ được ghi lại ở đây.",
          }}
        />
      )}
    </>
  );
}
