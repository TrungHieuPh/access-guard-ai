"use client";

import {
  createColumnHelper,
  tableFeatures,
  useTable,
  type ColumnHelper,
  type RowData,
} from "@tanstack/react-table";

import { PagedListFrame, type EmptyState } from "@/components/paged-list-frame";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { Page } from "@/lib/types";
import type { PagedList } from "@/lib/use-paged-list";

// Searching and paging happen on the server (usePagedList); the table only renders the page it is given.
const features = tableFeatures({});
type Features = typeof features;

export const columnHelper = <T extends RowData>() => createColumnHelper<Features, T>();

/** Mixed-value column list, exactly as `columnHelper<T>().columns([...])` returns it. */
export type TableColumns<T extends RowData> = ReturnType<ColumnHelper<Features, T>["columns"]>;

export function DataTable<T extends { id: string }>({
  columns,
  list,
  searchPlaceholder,
  empty,
}: {
  columns: TableColumns<T>;
  list: PagedList<Page<T>>;
  searchPlaceholder: string;
  empty: EmptyState;
}) {
  return (
    <PagedListFrame list={list} searchPlaceholder={searchPlaceholder} empty={empty}>
      {(page) => <Rows columns={columns} rows={page.items} />}
    </PagedListFrame>
  );
}

function Rows<T extends { id: string }>({ columns, rows }: { columns: TableColumns<T>; rows: T[] }) {
  const table = useTable({ features, columns, data: rows, getRowId: (row) => row.id });
  return (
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
  );
}
