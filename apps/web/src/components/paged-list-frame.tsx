"use client";

import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Inbox, SearchX, type LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { EmptyScreen } from "@/components/empty-screen";
import { ErrorAlert, LoadingRows } from "@/components/query-state";
import { SearchInput } from "@/components/search-input";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { Page } from "@/lib/types";
import type { PagedList } from "@/lib/use-paged-list";

const PAGE_SIZE_OPTIONS = [5, 10, 20, 50];

export interface EmptyState {
  icon?: LucideIcon;
  title: string;
  description: string;
  action?: ReactNode;
}

/** What every server-side list shares: search box, loading, error and empty states, and the pager. */
export function PagedListFrame<P extends Page<unknown>>({
  list,
  searchPlaceholder,
  empty,
  children,
}: {
  list: PagedList<P>;
  searchPlaceholder: string;
  empty: EmptyState;
  children: (page: P) => ReactNode;
}) {
  const t = useTranslations("search");
  const { page, error, isPending, isRefreshing, isEmpty } = list;
  if (isPending) return <LoadingRows />;
  if (isEmpty) {
    return <EmptyScreen icon={empty.icon ?? Inbox} title={empty.title} description={empty.description} action={empty.action} />;
  }

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <SearchInput value={list.searchText} onValueChange={list.setSearchText} placeholder={searchPlaceholder} />
      {error && <ErrorAlert error={error} />}
      {page && page.total === 0 && (
        <EmptyScreen icon={SearchX} title={t("noResultsTitle")} description={t("noResultsDescription")} />
      )}
      {page && page.total > 0 && (
        <>
          <div aria-busy={isRefreshing} className="min-w-0 transition-opacity aria-busy:opacity-60">
            {children(page)}
          </div>
          <Pager list={list} rowCount={page.total} />
        </>
      )}
    </div>
  );
}

function Pager<P extends Page<unknown>>({ list, rowCount }: { list: PagedList<P>; rowCount: number }) {
  const t = useTranslations("pagination");
  const { pageIndex, pageSize, setPageIndex, setPageSize } = list;
  const firstRow = pageIndex * pageSize + 1;
  const lastRow = Math.min(rowCount, firstRow + pageSize - 1);
  const lastPageIndex = Math.max(Math.ceil(rowCount / pageSize) - 1, 0);
  const canGoBack = pageIndex > 0;
  const canGoForward = pageIndex < lastPageIndex;

  return (
    <nav aria-label={t("label")} className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted-foreground">
      <p className="tabular-nums">{t("range", { first: firstRow, last: lastRow, total: rowCount })}</p>
      <div className="flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2">
          <span id="page-size-label">{t("pageSize")}</span>
          <Select value={String(pageSize)} onValueChange={(value) => setPageSize(Number(value))}>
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
        <span className="tabular-nums">{t("page", { current: pageIndex + 1, total: lastPageIndex + 1 })}</span>
        <div className="flex items-center gap-1">
          <PageButton label={t("first")} icon={<ChevronsLeft />} isDisabled={!canGoBack} onClick={() => setPageIndex(0)} />
          <PageButton
            label={t("previous")}
            icon={<ChevronLeft />}
            isDisabled={!canGoBack}
            onClick={() => setPageIndex(pageIndex - 1)}
          />
          <PageButton
            label={t("next")}
            icon={<ChevronRight />}
            isDisabled={!canGoForward}
            onClick={() => setPageIndex(pageIndex + 1)}
          />
          <PageButton
            label={t("last")}
            icon={<ChevronsRight />}
            isDisabled={!canGoForward}
            onClick={() => setPageIndex(lastPageIndex)}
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
