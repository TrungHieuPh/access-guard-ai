import { Check, Minus } from "lucide-react";
import { useTranslations } from "next-intl";
import { Fragment } from "react";

import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ACTION_STYLE, SYSTEM_LABEL } from "@/lib/labels";
import { SYSTEMS, type ChangeAction, type DiffItem } from "@/lib/types";
import { cn } from "@/lib/utils";

const CHANGE_ACTIONS: ChangeAction[] = ["ADD", "KEEP", "REVOKE"];
const COLUMN_COUNT = 5;

function HasPermission({ isPresent }: { isPresent: boolean }) {
  const t = useTranslations("diff");
  return isPresent ? (
    <Check className="mx-auto size-4" aria-label={t("present")} />
  ) : (
    <Minus className="mx-auto size-4 text-muted-foreground" aria-label={t("absent")} />
  );
}

export function DiffSummary({ diff }: { diff: DiffItem[] }) {
  const t = useTranslations("changeAction");
  return (
    <dl className="flex flex-wrap gap-6">
      {CHANGE_ACTIONS.map((action) => {
        const style = ACTION_STYLE[action];
        return (
          <div key={action} className="flex flex-col">
            <dd className={cn("text-xl font-semibold tabular-nums", style.textClass)}>
              {style.sign}
              {diff.filter((item) => item.action === action).length}
            </dd>
            <dt className="text-xs text-muted-foreground">{t(action)}</dt>
          </div>
        );
      })}
    </dl>
  );
}

function DiffRow({ item }: { item: DiffItem }) {
  const t = useTranslations("changeAction");
  const style = ACTION_STYLE[item.action];
  return (
    <TableRow className={style.rowClass}>
      <TableCell className={cn("font-semibold", style.textClass)}>
        {style.sign} {t(item.action)}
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
  const t = useTranslations("diff");
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="w-28">{t("change")}</TableHead>
          <TableHead>{t("resource")}</TableHead>
          <TableHead>{t("permission")}</TableHead>
          <TableHead className="w-16 text-center">{t("before")}</TableHead>
          <TableHead className="w-16 text-center">{t("after")}</TableHead>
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
                    {t("noPermissions")}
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
