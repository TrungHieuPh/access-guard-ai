import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans, Quicksand } from "next/font/google";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";

import { AppSidebar, MobileTopBar } from "@/components/app-sidebar";
import { HtmlLang } from "@/components/html-lang";
import { Providers } from "@/components/providers";
import { SidebarInset } from "@/components/ui/sidebar";
import { DEFAULT_LOCALE } from "@/i18n/config";

import "./globals.css";

/** Body and UI. */
const quicksand = Quicksand({ variable: "--font-quicksand", subsets: ["latin", "vietnamese"] });
/** Headings. */
const jakarta = Plus_Jakarta_Sans({ variable: "--font-jakarta", subsets: ["latin", "vietnamese"] });
/** Codes, ids and hashes. */
const jetbrainsMono = JetBrains_Mono({ variable: "--font-mono-jetbrains", subsets: ["latin", "vietnamese"], weight: ["400", "500"] });

const FONT_VARIABLES = [quicksand.variable, jakarta.variable, jetbrainsMono.variable].join(" ");

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("metadata");
  return { title: t("title"), description: t("description") };
}

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang={DEFAULT_LOCALE} className={`${FONT_VARIABLES} h-full antialiased`}>
      <body className="min-h-full">
        {/* The locale comes from a cookie (request-time data), so the localized tree streams inside Suspense. */}
        <Suspense fallback={null}>
          <LocalizedShell>{children}</LocalizedShell>
        </Suspense>
      </body>
    </html>
  );
}

function LocalizedShell({ children }: { children: React.ReactNode }) {
  return (
    <NextIntlClientProvider>
      <HtmlLang />
      <Providers>
        {/* usePathname suspends on dynamic routes (/requests/[id]) under cacheComponents. */}
        <Suspense fallback={null}>
          <AppSidebar />
        </Suspense>
        <SidebarInset className="min-w-0">
          <Suspense fallback={null}>
            <MobileTopBar />
          </Suspense>
          <div className="mx-auto flex w-full max-w-7xl min-w-0 flex-col gap-6 px-4 py-6 md:px-8">{children}</div>
        </SidebarInset>
      </Providers>
    </NextIntlClientProvider>
  );
}
