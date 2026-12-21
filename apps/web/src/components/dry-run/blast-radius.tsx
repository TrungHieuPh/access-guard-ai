import {
  CalendarDays,
  FileSpreadsheet,
  FolderGit2,
  FolderOpen,
  GitPullRequest,
  Radar,
  Ticket,
  type LucideIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Item, ItemContent, ItemDescription, ItemGroup, ItemMedia, ItemTitle } from "@/components/ui/item";
import { SYSTEM_LABEL } from "@/lib/labels";
import type { ImpactedResource } from "@/lib/types";

const KIND_ICON: Record<ImpactedResource["kind"], LucideIcon> = {
  REPO: FolderGit2,
  PULL_REQUEST: GitPullRequest,
  TICKET: Ticket,
  DRIVE: FolderOpen,
  CALENDAR: CalendarDays,
  ERP_DOCUMENT: FileSpreadsheet,
};

const describeResource = (item: ImpactedResource) =>
  item.detail ? `${SYSTEM_LABEL[item.system]}: ${item.detail}` : SYSTEM_LABEL[item.system];

export function BlastRadiusCard({ items }: { items: ImpactedResource[] }) {
  const t = useTranslations("blastRadius");
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Radar className="size-4" />
          {t("title", { count: items.length })}
        </CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-sm text-muted-foreground">{t("empty")}</p>
        ) : (
          <ItemGroup>
            {items.map((item) => {
              const Icon = KIND_ICON[item.kind];
              return (
                <Item key={`${item.system}|${item.name}`} size="xs">
                  <ItemMedia variant="icon">
                    <Icon />
                  </ItemMedia>
                  <ItemContent>
                    <ItemTitle>{item.name}</ItemTitle>
                    <ItemDescription>{describeResource(item)}</ItemDescription>
                  </ItemContent>
                </Item>
              );
            })}
          </ItemGroup>
        )}
      </CardContent>
    </Card>
  );
}
