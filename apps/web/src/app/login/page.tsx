"use client";

import { useMutation } from "@tanstack/react-query";
import { LogIn, ShieldCheck, UserRoundCog, UsersRound, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";

import { ErrorAlert } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import { saveSession } from "@/lib/session";
import type { Role } from "@/lib/types";

const DEMO_ROLES: { role: Role; icon: LucideIcon; title: string; capabilities: string[] }[] = [
  {
    role: "HR_MANAGER",
    icon: UsersRound,
    title: "HR Manager",
    capabilities: ["Tạo yêu cầu Onboarding, Transfer, Offboarding", "Chạy Dry-run và gửi duyệt"],
  },
  {
    role: "IT_ADMIN",
    icon: UserRoundCog,
    title: "IT Admin",
    capabilities: ["Duyệt và thực thi, hoặc từ chối yêu cầu", "Rollback, xử lý Ghost & Drift"],
  },
];

export default function LoginPage() {
  const router = useRouter();
  const login = useMutation({
    mutationFn: api.login,
    onSuccess: (session) => {
      saveSession(session);
      router.push("/requests");
    },
  });

  return (
    <div className="mx-auto flex min-h-[80svh] w-full max-w-2xl flex-col justify-center gap-6">
      <header className="flex items-center gap-3">
        <ShieldCheck className="size-7" />
        <div className="flex flex-col gap-0.5">
          <h1 className="text-lg font-semibold">ITOPS-19 Access Provisioning</h1>
          <p className="text-sm text-muted-foreground">Chọn vai trò demo để đăng nhập.</p>
        </div>
      </header>

      <div className="grid gap-4 sm:grid-cols-2">
        {DEMO_ROLES.map(({ role, icon: Icon, title, capabilities }) => {
          const isSigningIn = login.isPending && login.variables === role;
          return (
            <Card key={role}>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Icon className="size-4" />
                  {title}
                </CardTitle>
                <CardDescription>{role}</CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="flex list-disc flex-col gap-1 pl-4 text-sm">
                  {capabilities.map((capability) => (
                    <li key={capability}>{capability}</li>
                  ))}
                </ul>
              </CardContent>
              <CardFooter>
                <Button className="w-full" disabled={login.isPending} onClick={() => login.mutate(role)}>
                  {isSigningIn ? <Spinner data-icon="inline-start" /> : <LogIn data-icon="inline-start" />}
                  Vào với {title}
                </Button>
              </CardFooter>
            </Card>
          );
        })}
      </div>

      {login.error && <ErrorAlert title="Đăng nhập thất bại" error={login.error} />}
    </div>
  );
}
