import { useTranslations } from "next-intl";

import { StepDetail, type EmployeeNames } from "@/components/agent/step-detail";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import type { AgentRun } from "@/lib/types";

function collectNames({ items, steps }: AgentRun): EmployeeNames {
  const found = steps.flatMap((step) => (step.is_successful && step.tool === "find_employee" ? step.output : []));
  const people = items.flatMap(({ employee }) => employee ?? []);
  return new Map([...found, ...people].map(({ id, full_name }) => [id, full_name]));
}

/** What the agent looked at, in order: every tool call and what came back. */
export function RunSteps({ run }: { run: AgentRun }) {
  const t = useTranslations("agentRun");
  const toolText = useTranslations("agentTool");
  const { steps } = run;
  const names = collectNames(run);

  return (
    <section className="flex min-w-0 flex-col gap-1">
      <h3 className="text-sm font-semibold">{t("stepsTitle", { count: steps.length })}</h3>
      {steps.length === 0 && <p className="text-sm text-muted-foreground">{t("noSteps")}</p>}
      <Accordion type="multiple">
        {steps.map((step, index) => (
          <AccordionItem key={index} value={String(index)}>
            <AccordionTrigger>
              <span className="flex flex-1 flex-wrap items-center gap-2">
                <span className="text-muted-foreground tabular-nums">{index + 1}</span>
                {toolText(`${step.tool}.name`)}
                {!step.is_successful && <Badge variant="destructive">{t("stepFailed")}</Badge>}
                <span className="ml-auto text-xs font-normal text-muted-foreground tabular-nums">
                  {t("stepDuration", { ms: step.elapsed_ms })}
                </span>
              </span>
            </AccordionTrigger>
            <AccordionContent>
              <StepDetail step={step} names={names} />
            </AccordionContent>
          </AccordionItem>
        ))}
      </Accordion>
    </section>
  );
}
