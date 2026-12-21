"use client";

import { useQuery } from "@tanstack/react-query";
import { History } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";

import { ActionButton } from "@/components/action-button";
import { columnHelper, DataTable } from "@/components/data-table";
import { QueryState } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { api } from "@/lib/api";
import { NO_VALUE } from "@/lib/labels";
import type { Page, PageQuery, PolicyVersion, PolicyVersionSummary } from "@/lib/types";
import { useFormatDateTime } from "@/lib/use-format-date-time";
import { usePagedList } from "@/lib/use-paged-list";

import { PolicyChanges } from "./policy-changes";
import { PolicyRules } from "./policy-rules";
import { PolicyStatusBadge } from "./policy-status-badge";

type VersionRow = PolicyVersionSummary & { id: string };

const col = columnHelper<VersionRow>();

async function listVersionRows(query: PageQuery): Promise<Page<VersionRow>> {
  const page = await api.listPolicyVersions(query);
  return { ...page, items: page.items.map((version) => ({ ...version, id: String(version.number) })) };
}

/** Names wrap so that every column fits a laptop screen. */
function PersonName({ name }: { name: string }) {
  return <span className="block min-w-28 max-w-40 whitespace-normal">{name}</span>;
}

function useVersionColumns(onSelect: (number: number) => void) {
  const t = useTranslations("accessPolicy.history");
  const formatDateTime = useFormatDateTime();
  return useMemo(
    () =>
      col.columns([
        col.accessor("number", {
          header: t("columns.number"),
          cell: (info) => (
            <Button variant="link" className="h-auto p-0" onClick={() => onSelect(info.getValue())}>
              {t("versionName", { number: info.getValue() })}
            </Button>
          ),
        }),
        col.accessor("status", {
          header: t("columns.status"),
          cell: (info) => <PolicyStatusBadge status={info.getValue()} />,
        }),
        col.accessor("change_note", {
          header: t("columns.note"),
          cell: (info) => (
            <span className="line-clamp-2 min-w-48 max-w-md whitespace-normal">{info.getValue() ?? NO_VALUE}</span>
          ),
        }),
        col.accessor("created_by", {
          header: t("columns.createdBy"),
          cell: (info) => <PersonName name={info.getValue() ?? t("original")} />,
        }),
        col.accessor("reviewed_by", {
          header: t("columns.reviewedBy"),
          cell: (info) => <PersonName name={info.getValue() ?? NO_VALUE} />,
        }),
        col.accessor("updated_at", {
          header: t("columns.updatedAt"),
          cell: (info) => {
            const at = info.getValue();
            return <span className="tabular-nums">{at ? formatDateTime(at) : NO_VALUE}</span>;
          },
        }),
      ]),
    [t, formatDateTime, onSelect],
  );
}

function VersionPeople({ version }: { version: PolicyVersion }) {
  const t = useTranslations("accessPolicy.history");
  const rows = [
    { label: t("columns.createdBy"), value: version.created_by ?? t("original") },
    { label: t("columns.note"), value: version.change_note },
    { label: t("columns.reviewedBy"), value: version.reviewed_by },
    { label: t("reviewNote"), value: version.review_note },
  ];
  return (
    <dl className="grid gap-3 text-sm sm:grid-cols-2">
      {rows.map(({ label, value }) => (
        <div key={label} className="min-w-0">
          <dt className="text-xs text-muted-foreground">{label}</dt>
          <dd className="break-words">{value ?? NO_VALUE}</dd>
        </div>
      ))}
    </dl>
  );
}

interface VersionHistoryProps {
  active: PolicyVersion;
  /** An old version can only be brought back by an editor, and only when no other change is open. */
  canRestore: boolean;
  isRestoring: boolean;
  onRestore: (number: number) => void;
}

function VersionDetail({ number, active, canRestore, isRestoring, onRestore }: VersionHistoryProps & { number: number }) {
  const t = useTranslations("accessPolicy.history");
  const {
    data: version,
    isPending,
    error,
  } = useQuery({ queryKey: ["policy-version", number], queryFn: () => api.getPolicyVersion(number) });
  if (!version) return <QueryState isPending={isPending} error={error} />;
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PolicyStatusBadge status={version.status} />
        {canRestore && version.number !== active.number && (
          <ActionButton
            icon={History}
            label={t("restore")}
            variant="outline"
            isRunning={isRestoring}
            isDisabled={isRestoring}
            onRun={() => onRestore(version.number)}
          />
        )}
      </div>
      <VersionPeople version={version} />
      <section className="flex flex-col gap-3">
        <h3 className="font-heading text-base font-semibold">{t("changesTitle")}</h3>
        <PolicyChanges changes={version.changes} />
      </section>
      {/* Compared with itself: the marks for draft edits have no meaning in a closed version. */}
      <PolicyRules policy={version.policy} active={version.policy} />
    </div>
  );
}

/** Every version ever drafted, with who changed it, who decided, and its full text. */
export function VersionHistory(props: VersionHistoryProps) {
  const t = useTranslations("accessPolicy.history");
  const [selectedNumber, setSelectedNumber] = useState<number | null>(null);
  const columns = useVersionColumns(setSelectedNumber);
  const list = usePagedList({ queryKey: "policy-versions", fetchPage: listVersionRows });
  return (
    <>
      <DataTable
        columns={columns}
        list={list}
        searchPlaceholder={t("search")}
        empty={{ title: t("emptyTitle"), description: t("emptyDescription") }}
      />
      <Sheet open={selectedNumber !== null} onOpenChange={(isOpen) => !isOpen && setSelectedNumber(null)}>
        <SheetContent className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-2xl">
          {selectedNumber !== null && (
            <>
              <SheetHeader>
                <SheetTitle>{t("versionName", { number: selectedNumber })}</SheetTitle>
                <SheetDescription>{t("detailDescription")}</SheetDescription>
              </SheetHeader>
              <div className="px-6 pb-6">
                <VersionDetail number={selectedNumber} {...props} />
              </div>
            </>
          )}
        </SheetContent>
      </Sheet>
    </>
  );
}
