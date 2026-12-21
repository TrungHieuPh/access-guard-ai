"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BotOff, Plus, Send } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { RunHistory } from "@/components/agent/run-history";
import { RunResult } from "@/components/agent/run-result";
import { EmptyScreen } from "@/components/empty-screen";
import { PageHeader } from "@/components/page-header";
import { PeopleTextarea } from "@/components/people-textarea";
import { ErrorAlert, QueryState } from "@/components/query-state";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import { api } from "@/lib/api";
import type { AgentRun } from "@/lib/types";

// Same limits as MIN/MAX_MESSAGE_LENGTH in apps/api/app/schemas/agent.py.
const MESSAGE_LENGTH = { min: 5, max: 4000 };
const QUERY_KEYS_TO_REFRESH = ["agent-runs", "requests", "audit-logs"];

export default function AssistantPage() {
  const t = useTranslations("assistant");
  const { data: overview, isPending, error } = useQuery({ queryKey: ["agent-overview"], queryFn: api.getAgentOverview });

  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />
      <QueryState isPending={isPending} error={error} />
      {overview && (overview.configuration.is_enabled ? <AssistantWorkspace /> : <AgentDisabled />)}
    </>
  );
}

function AgentDisabled() {
  const t = useTranslations("assistant");
  return (
    <EmptyScreen
      icon={BotOff}
      title={t("disabledTitle")}
      description={t("disabledDescription")}
      action={
        <Button asChild>
          <Link href="/requests/new">
            <Plus data-icon="inline-start" />
            {t("useForm")}
          </Link>
        </Button>
      }
    />
  );
}

function AssistantWorkspace() {
  const t = useTranslations("assistant");
  const queryClient = useQueryClient();
  // Answers given in the table change the run, so it lives here and not in the mutation.
  const [currentRun, setCurrentRun] = useState<AgentRun | null>(null);
  const run = useMutation({
    mutationFn: api.runAgent,
    onMutate: () => setCurrentRun(null),
    onSuccess: setCurrentRun,
    onSettled: () => {
      for (const key of QUERY_KEYS_TO_REFRESH) queryClient.invalidateQueries({ queryKey: [key] });
    },
  });

  return (
    <>
      <MessageForm isRunning={run.isPending} onSend={run.mutate} />
      <div aria-live="polite" className="contents">
        {run.isPending && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Spinner />
            {t("running")}
          </p>
        )}
        {run.error && <ErrorAlert title={t("runFailed")} error={run.error} />}
        {currentRun && (
          <Card className="max-w-4xl">
            <CardContent className="pt-6">
              <RunResult run={currentRun} onRunChange={setCurrentRun} />
            </CardContent>
          </Card>
        )}
      </div>
      <section className="flex flex-col gap-3">
        <h2 className="font-heading text-base font-semibold">{t("historyTitle")}</h2>
        <RunHistory />
      </section>
    </>
  );
}

function MessageForm({ isRunning, onSend }: { isRunning: boolean; onSend: (message: string) => void }) {
  const t = useTranslations("assistant");
  const schema = useMemo(() => {
    const lengthError = t("messageLength", MESSAGE_LENGTH);
    return z.object({ message: z.string().trim().min(MESSAGE_LENGTH.min, lengthError).max(MESSAGE_LENGTH.max, lengthError) });
  }, [t]);
  const { control, handleSubmit, formState } = useForm({ resolver: zodResolver(schema), defaultValues: { message: "" } });
  const messageError = formState.errors.message;

  return (
    <form onSubmit={handleSubmit(({ message }) => onSend(message))} className="flex max-w-4xl flex-col items-start gap-3">
      <Field data-invalid={Boolean(messageError)}>
        <FieldLabel htmlFor="message">{t("message")}</FieldLabel>
        <Controller
          control={control}
          name="message"
          render={({ field }) => (
            <PeopleTextarea
              id="message"
              value={field.value}
              placeholder={t("messagePlaceholder")}
              isInvalid={Boolean(messageError)}
              onChange={field.onChange}
              onBlur={field.onBlur}
            />
          )}
        />
        <FieldDescription>{t("messageHint")}</FieldDescription>
        {messageError && <FieldError errors={[messageError]} />}
      </Field>
      <Button type="submit" disabled={isRunning}>
        {isRunning ? <Spinner data-icon="inline-start" /> : <Send data-icon="inline-start" />}
        {t("submit")}
      </Button>
    </form>
  );
}
