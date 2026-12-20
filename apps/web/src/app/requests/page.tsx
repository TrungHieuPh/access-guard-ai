"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Plus } from "lucide-react";
import Link from "next/link";

import { columnHelper, DataTable } from "@/components/data-table";
import { PageHeader } from "@/components/page-header";
import { QueryState } from "@/components/query-state";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { formatDateTime, formatJobRole, REQUEST_TYPE_LABEL } from "@/lib/labels";
import type { AccessRequest } from "@/lib/types";

const CreateRequestButton = () => (
  <Button asChild>
    <Link href="/requests/new">
      <Plus data-icon="inline-start" />
      Tạo yêu cầu
    </Link>
  </Button>
);

const col = columnHelper<AccessRequest>();
const columns = col.columns([
  col.accessor("id", {
    header: "Mã",
    cell: (info) => (
      <Button variant="link" className="h-auto p-0" asChild>
        <Link href={`/requests/${info.getValue()}`}>{info.getValue()}</Link>
      </Button>
    ),
  }),
  col.accessor("type", { header: "Loại", cell: (info) => REQUEST_TYPE_LABEL[info.getValue()] }),
  col.accessor((request) => request.employee.full_name, {
    id: "employee",
    header: "Nhân sự",
    cell: (info) => (
      <div className="flex flex-col">
        <span className="font-medium">{info.getValue()}</span>
        <span className="text-muted-foreground">{info.row.original.employee.email}</span>
      </div>
    ),
  }),
  col.display({
    id: "role_change",
    header: "Vai trò cũ và mới",
    cell: ({ row }) => (
      <span className="flex min-w-48 flex-wrap items-center gap-x-1.5 whitespace-normal">
        {formatJobRole(row.original.from_role)}
        <ArrowRight className="size-3.5 text-muted-foreground" aria-label="chuyển sang" />
        {formatJobRole(row.original.to_role)}
      </span>
    ),
  }),
  col.accessor("status", { header: "Trạng thái", cell: (info) => <StatusBadge status={info.getValue()} /> }),
  col.accessor("created_at", {
    header: "Tạo lúc",
    cell: (info) => <span className="tabular-nums">{formatDateTime(info.getValue())}</span>,
  }),
]);

export default function RequestsPage() {
  const { data, isPending, error } = useQuery({ queryKey: ["requests"], queryFn: api.listRequests });

  return (
    <>
      <PageHeader
        title="Yêu cầu cấp và thu hồi quyền"
        description="Mọi yêu cầu phải qua Dry-run và được IT_ADMIN duyệt trước khi thực thi."
        actions={<CreateRequestButton />}
      />
      <QueryState isPending={isPending} error={error} />
      {data && (
        <DataTable
          columns={columns}
          data={data}
          empty={{
            title: "Chưa có yêu cầu nào",
            description: "Tạo yêu cầu Onboarding, Internal Transfer hoặc Offboarding để bắt đầu.",
            action: <CreateRequestButton />,
          }}
        />
      )}
    </>
  );
}
