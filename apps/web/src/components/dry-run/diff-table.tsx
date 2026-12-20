import { Check, Minus } from "lucide-react";
import { Fragment } from "react";

import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ACTION_META, SYSTEM_LABEL } from "@/lib/labels";
import { SYSTEMS, type ChangeAction, type DiffItem } from "@/lib/types";
import { cn } from "@/lib/utils";

const CHANGE_ACTIONS: ChangeAction[] = ["ADD", "KEEP", "REVOKE"];
const COLUMN_COUNT = 5;

const HasPermission = ({ isPresent }: { isPresent: boolean }) =>
  isPresent ? (
    <Check className="mx-auto size-4" aria-label="có" />
  ) : (
    <Minus className="mx-auto size-4 text-muted-foreground" aria-label="không" />
  );

export function DiffSummary({ diff }: { diff: DiffItem[] }) {
  return (
    <dl className="flex flex-wrap gap-6">
      {CHANGE_ACTIONS.map((action) => {
        const meta = ACTION_META[action];
        return (
          <div key={action} className="flex flex-col">
            <dd className={cn("text-xl font-semibold tabular-nums", meta.textClass)}>
              {meta.sign}
              {diff.filter((item) => item.action === action).length}
            </dd>
            <dt className="text-xs text-muted-foreground">{meta.label}</dt>
          </div>
        );
      })}
    </dl>
  );
}

function DiffRow({ item }: { item: DiffItem }) {
  const meta = ACTION_META[item.action];
  return (
    <TableRow className={meta.rowClass}>
      <TableCell className={cn("font-semibold", meta.textClass)}>
        {meta.sign} {meta.label}
      </TableCell>
      <TableCell className="whitespace-normal">
        <span className="flex flex-wrap items-center gap-2">
          {item.resource}
          {item.note && <Badge variant="warning">{item.note}</Badge>}
        </span>
      </TableCell>
      <TableCell className="whitespace-normal text-muted-foreground">{item.permission}</TableCell>
      <TableCell>
        <HasPermission isPresent={item.action !== "ADD"} />
      </TableCell>
      <TableCell>
        <HasPermission isPresent={item.action !== "REVOKE"} />
      </TableCell>
    </TableRow>
  );
}

export function DiffTable({ diff }: { diff: DiffItem[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="w-28">Thay đổi</TableHead>
          <TableHead>Tài nguyên</TableHead>
          <TableHead>Quyền</TableHead>
          <TableHead className="w-16 text-center">Trước</TableHead>
          <TableHead className="w-16 text-center">Sau</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {SYSTEMS.map((system) => {
          const items = diff.filter((item) => item.system === system);
          return (
            <Fragment key={system}>
              <TableRow className="bg-muted hover:bg-muted">
                <TableHead colSpan={COLUMN_COUNT} scope="colgroup" className="h-8 font-semibold text-foreground">
                  {SYSTEM_LABEL[system]}
                </TableHead>
              </TableRow>
              {items.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={COLUMN_COUNT} className="text-muted-foreground">
                    Không có quyền, không thay đổi
                  </TableCell>
                </TableRow>
              ) : (
                items.map((item) => <DiffRow key={`${item.resource}|${item.permission}`} item={item} />)
              )}
            </Fragment>
          );
        })}
      </TableBody>
    </Table>
  );
}
