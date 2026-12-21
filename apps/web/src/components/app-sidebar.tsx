"use client";

import {
  BellRing,
  Bot,
  ClipboardList,
  MessageSquareText,
  Scale,
  ScrollText,
  ShieldCheck,
  TriangleAlert,
  UserCog,
} from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { usePathname } from "next/navigation";

import { LocaleSwitcher } from "@/components/locale-switcher";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarTrigger,
} from "@/components/ui/sidebar";
import { USE_MOCK } from "@/lib/api";
import { useSession } from "@/lib/session";

const LOGIN_PATH = "/login";

const NAV_ITEMS = [
  { href: "/requests", labelKey: "requests", icon: ClipboardList },
  { href: "/assistant", labelKey: "assistant", icon: MessageSquareText },
  { href: "/alerts", labelKey: "alerts", icon: BellRing },
  { href: "/policy", labelKey: "policy", icon: Scale },
  { href: "/audit-logs", labelKey: "auditLogs", icon: ScrollText },
  { href: "/agent", labelKey: "agent", icon: Bot },
] as const;

export function AppSidebar() {
  const t = useTranslations("nav");
  const pathname = usePathname();
  const session = useSession();

  if (pathname === LOGIN_PATH) return null;

  return (
    <Sidebar collapsible="offcanvas">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" asChild>
              <Link href="/requests">
                <ShieldCheck />
                <span className="grid flex-1 text-left leading-tight">
                  <span className="font-semibold">{t("brandTitle")}</span>
                  <span className="text-muted-foreground">{t("brandSubtitle")}</span>
                </span>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupContent>
            <SidebarMenu>
              {NAV_ITEMS.map(({ href, labelKey, icon: Icon }) => (
                <SidebarMenuItem key={href}>
                  <SidebarMenuButton asChild isActive={pathname === href || pathname.startsWith(`${href}/`)}>
                    <Link href={href}>
                      <Icon />
                      <span>{t(labelKey)}</span>
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        {USE_MOCK && (
          <Alert variant="warning">
            <TriangleAlert />
            <AlertDescription>{t("mockMode")}</AlertDescription>
          </Alert>
        )}
        <div className="flex flex-col gap-0.5 px-2 text-xs">
          {session ? (
            <>
              <span className="font-medium">{session.name}</span>
              <span className="text-muted-foreground">{session.role}</span>
            </>
          ) : (
            <span className="text-muted-foreground">{t("noRole")}</span>
          )}
        </div>
        <LocaleSwitcher className="w-full" />
        <Button variant="outline" size="sm" asChild>
          <Link href={LOGIN_PATH}>
            <UserCog data-icon="inline-start" />
            {t("switchRole")}
          </Link>
        </Button>
      </SidebarFooter>
    </Sidebar>
  );
}

/** The sidebar is off-canvas below the md breakpoint, so small screens need a trigger. */
export function MobileTopBar() {
  const t = useTranslations("nav");
  const pathname = usePathname();
  if (pathname === LOGIN_PATH) return null;

  return (
    <header className="flex h-12 items-center gap-2 border-b px-4 md:hidden">
      <SidebarTrigger />
      <span className="text-sm font-semibold">{t("brandTitle")}</span>
    </header>
  );
}
