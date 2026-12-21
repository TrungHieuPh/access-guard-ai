"use client";

import { Languages } from "lucide-react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";
import { useTransition } from "react";

import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { changeLocale } from "@/i18n/actions";
import { LOCALES } from "@/i18n/config";

export function LocaleSwitcher({ className }: { className?: string }) {
  const t = useTranslations("localeSwitcher");
  const locale = useLocale();
  const router = useRouter();
  const [isSwitching, startTransition] = useTransition();

  const switchTo = (next: string) =>
    startTransition(async () => {
      await changeLocale(next);
      router.refresh();
    });

  return (
    <Select value={locale} disabled={isSwitching} onValueChange={switchTo}>
      <SelectTrigger size="sm" aria-label={t("label")} className={className}>
        <Languages data-icon="inline-start" />
        {/* Explicit label: Radix only learns item labels after hydration, so SSR would render a blank trigger. */}
        <SelectValue>{t(`locales.${locale}`)}</SelectValue>
      </SelectTrigger>
      <SelectContent>
        <SelectGroup>
          {LOCALES.map((option) => (
            <SelectItem key={option} value={option} lang={option}>
              {t(`locales.${option}`)}
            </SelectItem>
          ))}
        </SelectGroup>
      </SelectContent>
    </Select>
  );
}
