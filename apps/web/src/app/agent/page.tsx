"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleCheck, KeyRound, Lock } from "lucide-react";
import { useTranslations } from "next-intl";

import { ConfigurationForm } from "@/components/agent/configuration-form";
import { RunHistory } from "@/components/agent/run-history";
import { PageHeader } from "@/components/page-header";
import { ErrorAlert, QueryState } from "@/components/query-state";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { useSession } from "@/lib/session";

const TABS = ["configuration", "runs"] as const;
const QUERY_KEYS_TO_REFRESH = ["agent-overview", "audit-logs"];

export default function AgentManagementPage() {
  const t = useTranslations("agentAdmin");
  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />
      <Tabs defaultValue={TABS[0]} className="gap-6">
        <TabsList>
          {TABS.map((tab) => (
            <TabsTrigger key={tab} value={tab}>
              {t(`tabs.${tab}`)}
            </TabsTrigger>
          ))}
        </TabsList>
        <TabsContent value="configuration">
          <ConfigurationTab />
        </TabsContent>
        <TabsContent value="runs" className="min-w-0">
          <RunHistory />
        </TabsContent>
      </Tabs>
    </>
  );
}

function ConfigurationTab() {
  const t = useTranslations("agentAdmin");
  const session = useSession();
  const queryClient = useQueryClient();
  const { data: overview, isPending, error } = useQuery({ queryKey: ["agent-overview"], queryFn: api.getAgentOverview });
  const save = useMutation({
    mutationFn: api.updateAgentConfiguration,
    // Wait for the refetch, so the form resets to the saved values before the button is enabled again.
    onSettled: () => Promise.all(QUERY_KEYS_TO_REFRESH.map((key) => queryClient.invalidateQueries({ queryKey: [key] }))),
  });
  if (!overview) return <QueryState isPending={isPending} error={error} />;

  // Only a convenience: the API refuses the change for any other role.
  const canEdit = session?.role === "IT_ADMIN";
  return (
    <div className="flex flex-col gap-6">
      {!canEdit && (
        <Alert>
          <Lock />
          <AlertTitle>{t("readOnlyTitle")}</AlertTitle>
          <AlertDescription>{t("readOnlyDescription")}</AlertDescription>
        </Alert>
      )}
      {overview.engine === "RULE_BASED" && (
        <Alert variant="warning">
          <KeyRound />
          <AlertTitle>{t("engineTitle")}</AlertTitle>
          <AlertDescription>{t("engineDescription")}</AlertDescription>
        </Alert>
      )}
      <ConfigurationForm
        key={overview.configuration.updated_at}
        overview={overview}
        canEdit={canEdit}
        isSaving={save.isPending}
        onSave={save.mutate}
      />
      {save.error && <ErrorAlert title={t("saveFailed")} error={save.error} />}
      {save.isSuccess && (
        <Alert variant="success">
          <CircleCheck />
          <AlertTitle>{t("saved")}</AlertTitle>
        </Alert>
      )}
    </div>
  );
}
