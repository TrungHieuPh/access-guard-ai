import { useTranslations } from "next-intl";
import type { ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import type { PolicyVersionStatus } from "@/lib/types";

const STATUS_VARIANT: Record<PolicyVersionStatus, ComponentProps<typeof Badge>["variant"]> = {
  DRAFT: "secondary",
  PENDING_APPROVAL: "warning",
  ACTIVE: "success",
  SUPERSEDED: "outline",
  REJECTED: "destructive",
  DISCARDED: "outline",
};

export function PolicyStatusBadge({ status }: { status: PolicyVersionStatus }) {
  const t = useTranslations("accessPolicy.status");
  return <Badge variant={STATUS_VARIANT[status]}>{t(status)}</Badge>;
}
