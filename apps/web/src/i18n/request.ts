import { cookies } from "next/headers";
import { getRequestConfig } from "next-intl/server";

import { DEFAULT_LOCALE, isLocale, LOCALE_COOKIE, TIME_ZONE, type Locale } from "@/i18n/config";
import type viMessages from "@/messages/vi.json";

type Messages = typeof viMessages;

// `satisfies Messages`: a key missing from en.json fails `tsc`, so the catalogs cannot drift apart.
const CATALOGS: Record<Locale, () => Promise<Messages>> = {
  vi: () => import("@/messages/vi.json").then((module) => module.default),
  en: () => import("@/messages/en.json").then((module) => module.default satisfies Messages),
};

// No locale segment in the URL: the language comes from a cookie set by the switcher (see actions.ts).
export default getRequestConfig(async () => {
  const cookieLocale = (await cookies()).get(LOCALE_COOKIE)?.value;
  const locale = isLocale(cookieLocale) ? cookieLocale : DEFAULT_LOCALE;
  return { locale, timeZone: TIME_ZONE, messages: await CATALOGS[locale]() };
});
