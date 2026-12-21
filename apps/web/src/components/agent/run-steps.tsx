import { useTranslations } from "next-intl";

import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import type { AgentStep } from "@/lib/types";

const JSON_INDENT = 2;

function CodeBlock({ label, code }: { label: string; code: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <span className="text-xs text-muted-foreground">{label}</span>
      <pre className="max-h-64 overflow-auto rounded-md bg-muted p-3 font-mono text-xs whitespace-pre-wrap break-words text-foreground">
        {code}
      </pre>
    </div>
  );
}

/** What the agent looked at, in order: every tool call with its input and output. */
export function RunSteps({ steps }: { steps: AgentStep[] }) {
  const t = useTranslations("agentRun");
  const toolText = useTranslations("agentTool");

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
            <AccordionContent className="flex flex-col gap-3">
              <CodeBlock label={t("arguments")} code={JSON.stringify(step.arguments, null, JSON_INDENT)} />
              <CodeBlock label={t("output")} code={step.output} />
            </AccordionContent>
          </AccordionItem>
        ))}
      </Accordion>
    </section>
  );
}
