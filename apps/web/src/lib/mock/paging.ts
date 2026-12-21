import type { Page, PageQuery } from "@/lib/types";

const COMBINING_MARKS = /\p{M}/gu;

const toSearchKey = (text: string) =>
  text.toLowerCase().replaceAll("đ", "d").replaceAll("_", " ").normalize("NFD").replace(COMBINING_MARKS, "");

/** Same search and paging rules as apps/api/app/services/repositories/paging.py. */
export function paginate<T>(rows: T[], query: PageQuery, readSearchable: (row: T) => (string | null)[]): Page<T> {
  const words = toSearchKey(query.search).split(/\s+/).filter(Boolean);
  const matches = rows.filter((row) => {
    const key = toSearchKey(readSearchable(row).join(" "));
    return words.every((word) => key.includes(word));
  });
  return {
    items: structuredClone(matches.slice(query.offset, query.offset + query.limit)),
    total: matches.length,
    limit: query.limit,
    offset: query.offset,
  };
}
