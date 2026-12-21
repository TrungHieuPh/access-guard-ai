"use client";

import { useMutation } from "@tanstack/react-query";
import { LogIn, ShieldCheck, UserRoundCog, UsersRound, type LucideIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";

import { LocaleSwitcher } from "@/components/locale-switcher";
import { ErrorAlert } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import { saveSession } from "@/lib/session";
import type { Role } from "@/lib/types";

/** Title and capabilities of each role are `login.roles.<ROLE>.*` in the message catalog. */
const DEMO_ROLES: { role: Role; icon: LucideIcon }[] = [
  { role: "HR_MANAGER", icon: UsersRound },
  { role: "IT_ADMIN", icon: UserRoundCog },
];

const CAPABILITY_KEYS = ["primary", "secondary"] as const;

export default function LoginPage() {
  const t = useTranslations("login");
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
        <div className="flex flex-1 flex-col gap-0.5">
          <h1 className="text-lg font-semibold">{t("title")}</h1>
          <p className="text-sm text-muted-foreground">{t("subtitle")}</p>
        </div>
        <LocaleSwitcher className="w-36" />
      </header>

      <div className="grid gap-4 sm:grid-cols-2">
        {DEMO_ROLES.map(({ role, icon: Icon }) => {
          const isSigningIn = login.isPending && login.variables === role;
          const title = t(`roles.${role}.title`);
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
                  {CAPABILITY_KEYS.map((key) => (
                    <li key={key}>{t(`roles.${role}.capabilities.${key}`)}</li>
                  ))}
                </ul>
              </CardContent>
              <CardFooter>
                <Button className="w-full" disabled={login.isPending} onClick={() => login.mutate(role)}>
                  {isSigningIn ? <Spinner data-icon="inline-start" /> : <LogIn data-icon="inline-start" />}
                  {t("signInAs", { title })}
                </Button>
              </CardFooter>
            </Card>
          );
        })}
      </div>

      {login.error && <ErrorAlert title={t("failed")} error={login.error} />}
    </div>
  );
}
