"use client";

import { BellRing, ClipboardList, ScrollText, ShieldCheck, TriangleAlert, UserCog } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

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
  { href: "/requests", label: "Yêu cầu cấp quyền", icon: ClipboardList },
  { href: "/alerts", label: "Ghost & Drift", icon: BellRing },
  { href: "/audit-logs", label: "Audit log", icon: ScrollText },
];

export function AppSidebar() {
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
                  <span className="font-semibold">ITOPS-19</span>
                  <span className="text-muted-foreground">Access provisioning</span>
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
              {NAV_ITEMS.map(({ href, label, icon: Icon }) => (
                <SidebarMenuItem key={href}>
                  <SidebarMenuButton asChild isActive={pathname === href || pathname.startsWith(`${href}/`)}>
                    <Link href={href}>
                      <Icon />
                      <span>{label}</span>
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
            <AlertDescription>Mock mode: dữ liệu giả trong trình duyệt.</AlertDescription>
          </Alert>
        )}
        <div className="flex flex-col gap-0.5 px-2 text-xs">
          {session ? (
            <>
              <span className="font-medium">{session.name}</span>
              <span className="text-muted-foreground">{session.role}</span>
            </>
          ) : (
            <span className="text-muted-foreground">Chưa chọn vai trò</span>
          )}
        </div>
        <Button variant="outline" size="sm" asChild>
          <Link href={LOGIN_PATH}>
            <UserCog data-icon="inline-start" />
            Đổi vai trò
          </Link>
        </Button>
      </SidebarFooter>
    </Sidebar>
  );
}

/** The sidebar is off-canvas below the md breakpoint, so small screens need a trigger. */
export function MobileTopBar() {
  const pathname = usePathname();
  if (pathname === LOGIN_PATH) return null;

  return (
    <header className="flex h-12 items-center gap-2 border-b px-4 md:hidden">
      <SidebarTrigger />
      <span className="text-sm font-semibold">ITOPS-19</span>
    </header>
  );
}
