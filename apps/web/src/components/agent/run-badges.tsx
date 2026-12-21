import { useTranslations } from "next-intl";
import type { ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import { AGENT_OUTCOMES, type AgentEngine, type AgentOutcome, type AgentRun } from "@/lib/types";

const OUTCOME_VARIANT: Record<AgentOutcome, ComponentProps<typeof Badge>["variant"]> = {
  DRAFT_CREATED: "success",
  PROPOSED: "info",
  NEEDS_CLARIFICATION: "warning",
  BLOCKED: "destructive",
  NO_CHANGE: "outline",
};

export function OutcomeBadge({ outcome }: { outcome: AgentOutcome }) {
  const t = useTranslations("agentRun.outcome");
  return <Badge variant={OUTCOME_VARIANT[outcome]}>{t(outcome)}</Badge>;
}

/** The outcomes of a run, with how many people each one covers. */
export function RunOutcomes({ run: { items } }: { run: AgentRun }) {
  const t = useTranslations("agentRun");
  if (items.length === 0) return <OutcomeBadge outcome="NEEDS_CLARIFICATION" />;
  if (items.length === 1) return <OutcomeBadge outcome={items[0].outcome} />;
  const counts = AGENT_OUTCOMES.map((outcome) => ({ outcome, count: items.filter((item) => item.outcome === outcome).length }));
  return (
    <span className="flex flex-wrap gap-1">
      {counts
        .filter(({ count }) => count > 0)
        .map(({ outcome, count }) => (
          <Badge key={outcome} variant={OUTCOME_VARIANT[outcome]}>
            {t("outcomeCount", { outcome: t(`outcome.${outcome}`), count })}
          </Badge>
        ))}
    </span>
  );
}

export function EngineBadge({ engine }: { engine: AgentEngine }) {
  const t = useTranslations("agentRun.engine");
  return <Badge variant="outline">{t(engine)}</Badge>;
}
