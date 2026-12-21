import type { ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import type { RequestStatus, Severity } from "@/lib/types";

type BadgeVariant = ComponentProps<typeof Badge>["variant"];

const STATUS_VARIANT: Record<RequestStatus, BadgeVariant> = {
  DRAFT: "secondary",
  DRY_RUN: "info",
  PENDING_HITL: "warning",
  EXECUTED: "success",
  ROLLED_BACK: "outline",
  REJECTED: "destructive",
};

const SEVERITY_VARIANT: Record<Severity, BadgeVariant> = {
  CRITICAL: "destructive",
  HIGH: "warning",
  MEDIUM: "secondary",
  LOW: "outline",
};

export const StatusBadge = ({ status }: { status: RequestStatus }) => (
  <Badge variant={STATUS_VARIANT[status]}>{status}</Badge>
);

export const SeverityBadge = ({ severity }: { severity: Severity }) => (
  <Badge variant={SEVERITY_VARIANT[severity]}>{severity}</Badge>
);
