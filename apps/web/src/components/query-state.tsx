import { CircleAlert } from "lucide-react";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { errorMessage } from "@/lib/api";

const SKELETON_ROW_COUNT = 5;

export function LoadingRows({ rows = SKELETON_ROW_COUNT }: { rows?: number }) {
  return (
    <div className="flex flex-col gap-2" aria-busy="true" aria-label="Đang tải">
      {Array.from({ length: rows }, (_, index) => (
        <Skeleton key={index} className="h-9 w-full" />
      ))}
    </div>
  );
}

export function ErrorAlert({ title = "Không tải được dữ liệu", error }: { title?: string; error: unknown }) {
  return (
    <Alert variant="destructive">
      <CircleAlert />
      <AlertTitle>{title}</AlertTitle>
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
