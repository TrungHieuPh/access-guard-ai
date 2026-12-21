"use client";

import { useLocale } from "next-intl";
import { useEffect } from "react";

/**
 * Keeps `<html lang>` in sync with the viewer's language. The root `<html>` is prerendered with the
 * default locale (reading the cookie there would make every route dynamic), so the active locale is
 * applied once the localized subtree renders.
 */
export function HtmlLang() {
  const locale = useLocale();
  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  return null;
}
