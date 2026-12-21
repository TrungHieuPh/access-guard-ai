import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import type { Page, PageQuery } from "@/lib/types";

const DEFAULT_PAGE_SIZE = 10;
const SEARCH_DELAY_MS = 300;

interface ListView {
  pageIndex: number;
  pageSize: number;
  search: string;
}

/** One list of the API: search and paging run on the server, so the browser only ever holds one page. */
export function usePagedList<P extends Page<unknown>>({
  queryKey,
  fetchPage,
  pageSize = DEFAULT_PAGE_SIZE,
}: {
  queryKey: string;
  fetchPage: (query: PageQuery) => Promise<P>;
  pageSize?: number;
}) {
  const [searchText, setSearchText] = useState("");
  const [view, setView] = useState<ListView>({ pageIndex: 0, pageSize, search: "" });

  // The API is asked once typing stops. A new search starts at its first page.
  useEffect(() => {
    const search = searchText.trim();
    const timer = setTimeout(
      () => setView((current) => (current.search === search ? current : { ...current, search, pageIndex: 0 })),
      SEARCH_DELAY_MS,
    );
    return () => clearTimeout(timer);
  }, [searchText]);

  const query: PageQuery = { limit: view.pageSize, offset: view.pageIndex * view.pageSize, search: view.search };
  const { data, isPending, error, isPlaceholderData } = useQuery({
    queryKey: [queryKey, query],
    queryFn: () => fetchPage(query),
    placeholderData: keepPreviousData,
  });

  return {
    page: data,
    isPending,
    error,
    /** The rows on screen belong to the previous page or search, or the search is about to change. */
    isRefreshing: isPlaceholderData || searchText.trim() !== view.search,
    /** There is nothing at all, as opposed to nothing that matches the search. */
    isEmpty: data?.total === 0 && !isPlaceholderData && searchText === "" && view.search === "",
    searchText,
    setSearchText,
    pageIndex: view.pageIndex,
    pageSize: view.pageSize,
    setPageIndex: (pageIndex: number) => setView((current) => ({ ...current, pageIndex })),
    setPageSize: (size: number) => setView((current) => ({ ...current, pageSize: size, pageIndex: 0 })),
  };
}

export type PagedList<P extends Page<unknown>> = ReturnType<typeof usePagedList<P>>;
