import { useTranslations } from "next-intl";
import type { ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import type { AgentEngine, AgentOutcome } from "@/lib/types";

const OUTCOME_VARIANT: Record<AgentOutcome, ComponentProps<typeof Badge>["variant"]> = {
  DRAFT_CREATED: "success",
  PROPOSED: "info",
  NEEDS_CLARIFICATION: "warning",
  BLOCKED: "destructive",
};

export function OutcomeBadge({ outcome }: { outcome: AgentOutcome }) {
  const t = useTranslations("agentRun.outcome");
  return <Badge variant={OUTCOME_VARIANT[outcome]}>{t(outcome)}</Badge>;
}

export function EngineBadge({ engine }: { engine: AgentEngine }) {
  const t = useTranslations("agentRun.engine");
  return <Badge variant="outline">{t(engine)}</Badge>;
}
