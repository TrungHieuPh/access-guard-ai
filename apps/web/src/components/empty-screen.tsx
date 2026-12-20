import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty";

export interface EmptyScreenProps {
  icon: LucideIcon;
  title: string;
  description: string;
  action?: ReactNode;
}

/** Full-height "nothing here yet" panel for a page or data region without data. */
export function EmptyScreen({ icon: Icon, title, description, action }: EmptyScreenProps) {
  return (
    <Empty className="min-h-[26rem] gap-6 rounded-bc-xl border border-solid bg-card px-6 py-16">
      <EmptyHeader className="max-w-md gap-3">
        <EmptyMedia className="mb-3 size-20 rounded-full bg-bc-action-surface text-bc-azure [&_svg]:size-9">
          <Icon strokeWidth={1.5} aria-hidden />
        </EmptyMedia>
        <EmptyTitle className="text-lg font-semibold">{title}</EmptyTitle>
        <EmptyDescription className="text-sm/relaxed">{description}</EmptyDescription>
      </EmptyHeader>
      {action && <EmptyContent>{action}</EmptyContent>}
    </Empty>
  );
}
