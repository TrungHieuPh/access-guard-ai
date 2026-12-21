import { useTranslations } from "next-intl";

import type { PolicyChange, PolicyFieldChange } from "@/lib/types";

/** A new item has nothing before it, so its values need no "before" or "after" word. */
function FieldChange({ change, isNewItem }: { change: PolicyFieldChange; isNewItem: boolean }) {
  const t = useTranslations("accessPolicy.changes");
  return (
    <div className="grid gap-x-3 sm:grid-cols-[8rem_minmax(0,1fr)]">
      <dt className="text-muted-foreground">{t(`field.${change.field}`)}</dt>
      <dd className="flex min-w-0 flex-col break-words">
        {change.before && (
          <span>
            <span className="text-muted-foreground">{t("before")}</span> <del>{change.before}</del>
          </span>
        )}
        {change.after && (
          <span>
            {!isNewItem && <span className="text-muted-foreground">{t("after")} </span>}
            {change.after}
          </span>
        )}
      </dd>
    </div>
  );
}

/** What a version changes compared with the rules it replaces, for the approver to read. */
export function PolicyChanges({ changes }: { changes: PolicyChange[] }) {
  const t = useTranslations("accessPolicy.changes");
  if (changes.length === 0) return <p className="text-sm text-muted-foreground">{t("none")}</p>;
  return (
    <ul className="flex flex-col text-sm">
      {changes.map((change) => (
        <li key={`${change.section}-${change.key}`} className="flex flex-col gap-2 border-b py-3 first:pt-0 last:border-b-0">
          <p>
            <span className="font-semibold">{t(`kind.${change.kind}.${change.section}`)}</span> {change.label}
          </p>
          {change.fields.length > 0 && (
            <dl className="flex flex-col gap-1.5">
              {change.fields.map((field) => (
                <FieldChange key={field.field} change={field} isNewItem={change.kind === "ADDED"} />
              ))}
            </dl>
          )}
        </li>
      ))}
    </ul>
  );
}
