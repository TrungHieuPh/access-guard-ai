import { ArrowLeftRight, OctagonAlert, ShieldCheck } from "lucide-react";
import { useTranslations } from "next-intl";

import { SeverityBadge } from "@/components/status-badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { entitlementLabel } from "@/lib/labels";
import type { SodViolation } from "@/lib/types";

function ViolationRow({ violation }: { violation: SodViolation }) {
  const t = useTranslations("sod");
  const [first, second] = violation.conflicting;
  return (
    <li className="flex flex-col gap-1.5 border-t pt-2">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">{violation.rule_id}</span>
        <SeverityBadge severity={violation.severity} />
        <span>{violation.title}</span>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Badge variant="outline">{entitlementLabel(first)}</Badge>
        <ArrowLeftRight className="size-3.5" aria-label={t("conflictsWith")} />
        <Badge variant="outline">{entitlementLabel(second)}</Badge>
      </div>
    </li>
  );
}

export function SodAlert({ violations }: { violations: SodViolation[] }) {
  const t = useTranslations("sod");

  if (violations.length === 0) {
    return (
      <Alert variant="success">
        <ShieldCheck />
        <AlertTitle>{t("noneTitle")}</AlertTitle>
        <AlertDescription>{t("noneDescription")}</AlertDescription>
      </Alert>
    );
  }

  const isBlocked = violations.some((violation) => violation.severity === "CRITICAL");
  const count = violations.length;
  return (
    <Alert variant="destructive">
      <OctagonAlert />
      <AlertTitle>{isBlocked ? t("blockedTitle", { count }) : t("reviewTitle", { count })}</AlertTitle>
      <AlertDescription>
        <p>{t("description")}</p>
        <ul className="mt-2 flex w-full flex-col gap-2 text-foreground">
          {violations.map((violation) => (
            <ViolationRow key={violation.rule_id} violation={violation} />
          ))}
        </ul>
      </AlertDescription>
    </Alert>
  );
}
