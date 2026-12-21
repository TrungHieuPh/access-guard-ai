import { CircleAlert } from "lucide-react";
import { useTranslations } from "next-intl";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { errorMessage } from "@/lib/api";

const SKELETON_ROW_COUNT = 5;

export function LoadingRows({ rows = SKELETON_ROW_COUNT }: { rows?: number }) {
  const t = useTranslations("common");
  return (
    <div className="flex flex-col gap-2" aria-busy="true" aria-label={t("loading")}>
      {Array.from({ length: rows }, (_, index) => (
        <Skeleton key={index} className="h-9 w-full" />
      ))}
    </div>
  );
}

export function ErrorAlert({ title, error }: { title?: string; error: unknown }) {
  const t = useTranslations("common");
  return (
    <Alert variant="destructive">
      <CircleAlert />
      <AlertTitle>{title ?? t("loadError")}</AlertTitle>
      <AlertDescription>{errorMessage(error)}</AlertDescription>
    </Alert>
  );
}

/** Loading and error states of a data region; renders nothing once data is there. */
export function QueryState({ isPending, error }: { isPending: boolean; error: unknown }) {
  if (isPending) return <LoadingRows />;
  if (error) return <ErrorAlert error={error} />;
  return null;
}
