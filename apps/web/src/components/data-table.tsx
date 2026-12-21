"use client";

import {
  createColumnHelper,
  createPaginatedRowModel,
  rowPaginationFeature,
  tableFeatures,
  useTable,
  type ColumnHelper,
  type PaginationState,
  type RowData,
} from "@tanstack/react-table";
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Inbox } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";

import { EmptyScreen } from "@/components/empty-screen";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

const features = tableFeatures({ rowPaginationFeature, paginatedRowModel: createPaginatedRowModel() });
type Features = typeof features;

const PAGE_SIZE_OPTIONS = [5, 10, 20, 50];
const DEFAULT_PAGE_SIZE = 10;

export const columnHelper = <T extends RowData>() => createColumnHelper<Features, T>();

/** Mixed-value column list, exactly as `columnHelper<T>().columns([...])` returns it. */
export type TableColumns<T extends RowData> = ReturnType<ColumnHelper<Features, T>["columns"]>;

export interface EmptyState {
  title: string;
  description: string;
  action?: ReactNode;
}

export function DataTable<T extends { id: string }>({
  columns,
  data,
  empty,
}: {
  columns: TableColumns<T>;
  data: T[];
  empty: EmptyState;
}) {
  const [pagination, setPagination] = useState<PaginationState>({ pageIndex: 0, pageSize: DEFAULT_PAGE_SIZE });
  const table = useTable({
    features,
    columns,
    data,
    getRowId: (row) => row.id,
    state: { pagination },
    onPaginationChange: setPagination,
  });

  if (data.length === 0) {
    return <EmptyScreen icon={Inbox} title={empty.title} description={empty.description} action={empty.action} />;
  }

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <Table>
        <TableHeader>
          {table.getHeaderGroups().map((group) => (
            <TableRow key={group.id}>
              {group.headers.map((header) => (
                <TableHead key={header.id}>{header.isPlaceholder ? null : <table.FlexRender header={header} />}</TableHead>
              ))}
            </TableRow>
          ))}
        </TableHeader>
        <TableBody>
          {table.getRowModel().rows.map((row) => (
            <TableRow key={row.id}>
              {row.getAllCells().map((cell) => (
                <TableCell key={cell.id}>
                  <table.FlexRender cell={cell} />
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <TablePagination
        pagination={pagination}
        rowCount={data.length}
        pageCount={table.getPageCount()}
        onPageIndexChange={(pageIndex) => setPagination((current) => ({ ...current, pageIndex }))}
        onPageSizeChange={(pageSize) => setPagination({ pageIndex: 0, pageSize })}
      />
    </div>
  );
}

function TablePagination({
  pagination,
  rowCount,
  pageCount,
  onPageIndexChange,
  onPageSizeChange,
}: {
  pagination: PaginationState;
  rowCount: number;
  pageCount: number;
  onPageIndexChange: (pageIndex: number) => void;
  onPageSizeChange: (pageSize: number) => void;
}) {
  const t = useTranslations("pagination");
  const { pageIndex, pageSize } = pagination;
  const firstRow = pageIndex * pageSize + 1;
  const lastRow = Math.min(rowCount, firstRow + pageSize - 1);
  const lastPageIndex = Math.max(pageCount - 1, 0);
  const canGoBack = pageIndex > 0;
  const canGoForward = pageIndex < lastPageIndex;

  return (
    <nav aria-label={t("label")} className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted-foreground">
      <p className="tabular-nums">
        {t("range", { first: firstRow, last: lastRow, total: rowCount })}
      </p>
      <div className="flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2">
          <span id="page-size-label">{t("pageSize")}</span>
          <Select value={String(pageSize)} onValueChange={(value) => onPageSizeChange(Number(value))}>
            <SelectTrigger size="sm" aria-labelledby="page-size-label" className="w-20">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectGroup>
                {PAGE_SIZE_OPTIONS.map((option) => (
                  <SelectItem key={option} value={String(option)}>
                    {option}
                  </SelectItem>
                ))}
              </SelectGroup>
            </SelectContent>
          </Select>
        </div>
        <span className="tabular-nums">
          {t("page", { current: pageIndex + 1, total: lastPageIndex + 1 })}
        </span>
        <div className="flex items-center gap-1">
          <PageButton label={t("first")} icon={<ChevronsLeft />} isDisabled={!canGoBack} onClick={() => onPageIndexChange(0)} />
          <PageButton
            label={t("previous")}
            icon={<ChevronLeft />}
            isDisabled={!canGoBack}
            onClick={() => onPageIndexChange(pageIndex - 1)}
          />
          <PageButton
            label={t("next")}
            icon={<ChevronRight />}
            isDisabled={!canGoForward}
            onClick={() => onPageIndexChange(pageIndex + 1)}
          />
          <PageButton
            label={t("last")}
            icon={<ChevronsRight />}
            isDisabled={!canGoForward}
            onClick={() => onPageIndexChange(lastPageIndex)}
          />
        </div>
      </div>
    </nav>
  );
}

function PageButton({
  label,
  icon,
  isDisabled,
  onClick,
}: {
  label: string;
  icon: ReactNode;
  isDisabled: boolean;
  onClick: () => void;
}) {
  return (
    <Button variant="outline" size="icon-sm" aria-label={label} disabled={isDisabled} onClick={onClick}>
      {icon}
    </Button>
  );
}
