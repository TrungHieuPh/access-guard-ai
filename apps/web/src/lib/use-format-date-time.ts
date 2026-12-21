import { useFormatter } from "next-intl";
import { useCallback } from "react";

/** Short date and time in the viewer's locale and the app time zone (see src/i18n/request.ts). */
export function useFormatDateTime(): (iso: string) => string {
  const format = useFormatter();
  return useCallback((iso: string) => format.dateTime(new Date(iso), { dateStyle: "short", timeStyle: "short" }), [format]);
}
