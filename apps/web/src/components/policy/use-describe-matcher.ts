import { useTranslations } from "next-intl";

import { SYSTEM_LABEL } from "@/lib/labels";
import type { HighRiskEntitlement, PermissionMatcher } from "@/lib/types";

/** Words for one side of a SoD rule, e.g. "ERP / AP, GL: any permission except View Reports". */
export function useDescribeMatcher() {
  const t = useTranslations("accessPolicy");
  return ({ system, resources, permission, excluded_permissions }: PermissionMatcher) => {
    const anyPermission =
      excluded_permissions.length > 0
        ? t("exceptPermissions", { permissions: excluded_permissions.join(", ") })
        : t("anyPermission");
    return t("permission", {
      system: SYSTEM_LABEL[system],
      resource: resources.join(", ") || t("anyResource"),
      permission: permission ?? anyPermission,
    });
  };
}

export function useDescribeHighRisk() {
  const describeMatcher = useDescribeMatcher();
  return ({ system, resource, permission }: HighRiskEntitlement) =>
    describeMatcher({ system, resources: resource ? [resource] : [], permission, excluded_permissions: [] });
}
