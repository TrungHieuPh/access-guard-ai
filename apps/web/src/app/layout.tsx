import type { Metadata } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans, Quicksand } from "next/font/google";
import { Suspense } from "react";

import { AppSidebar, MobileTopBar } from "@/components/app-sidebar";
import { Providers } from "@/components/providers";
import { SidebarInset } from "@/components/ui/sidebar";

import "./globals.css";

/** Body and UI. */
const quicksand = Quicksand({ variable: "--font-quicksand", subsets: ["latin", "vietnamese"] });
/** Headings. */
const jakarta = Plus_Jakarta_Sans({ variable: "--font-jakarta", subsets: ["latin", "vietnamese"] });
/** Codes, ids and hashes. */
const jetbrainsMono = JetBrains_Mono({ variable: "--font-mono-jetbrains", subsets: ["latin", "vietnamese"], weight: ["400", "500"] });

const FONT_VARIABLES = [quicksand.variable, jakarta.variable, jetbrainsMono.variable].join(" ");

export const metadata: Metadata = {
  title: "ITOPS-19 Access Provisioning",
  description: "AI Agent Onboarding/Offboarding: Dry-run, Blast Radius, SoD & Drift detection",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="vi" className={`${FONT_VARIABLES} h-full antialiased`}>
      <body className="min-h-full">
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
      </body>
    </html>
  );
}
