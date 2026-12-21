"use client";

import { RotateCw } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId } from "react";

import { EmployeeSummaryText } from "@/components/employee-options";
import { EmployeePicker } from "@/components/employee-picker";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { formatJobRole } from "@/lib/labels";
import type { AgentClarification, AgentRunItem, Employee, JobRole, RequestType, ResolveRunItemInput } from "@/lib/types";

const ALL_TYPES: RequestType[] = ["ONBOARDING", "INTERNAL_TRANSFER", "OFFBOARDING"];
/** Somebody who has left cannot move to another role, but can come back. */
const TYPES_AFTER_LEAVING: RequestType[] = ["ONBOARDING", "OFFBOARDING"];

interface FixProps {
  isDisabled: boolean;
  onResolve: (answer: ResolveRunItemInput) => void;
}

/** What is missing, in words. Only a question about the whole message is in the agent's own words. */
export function ClarificationText({ clarification }: { clarification: AgentClarification }) {
  const t = useTranslations("agentRun");
  const { code, question, limit } = clarification;
  if (code === "QUESTION") return <p>{question}</p>;
  if (code === "TOO_MANY_PEOPLE") return <p>{t("clarification.TOO_MANY_PEOPLE", { limit: limit ?? 0 })}</p>;
  if (code === "CHECK_FAILED") return <p>{t("clarification.CHECK_FAILED", { reason: question ?? "" })}</p>;
  return <p>{t(`clarification.${code}`)}</p>;
}

function EmployeeChoice({ employees, isDisabled, onResolve }: FixProps & { employees: Employee[] }) {
  const t = useTranslations("agentRun");
  return (
    <ul className="grid gap-2 sm:grid-cols-2" aria-label={t("employeeOptions")}>
      {employees.map((employee) => (
        <li key={employee.id} className="flex min-w-0">
          <Button
            type="button"
            variant="outline"
            disabled={isDisabled}
            onClick={() => onResolve({ employee_id: employee.id })}
            className="h-auto min-w-0 flex-1 justify-start px-3 py-2 whitespace-normal"
          >
            <EmployeeSummaryText employee={employee} />
          </Button>
        </li>
      ))}
    </ul>
  );
}

function SomeoneElse({ isFirstChoice, isDisabled, onResolve }: FixProps & { isFirstChoice: boolean }) {
  const t = useTranslations("agentRun");
  const id = useId();
  return (
    <div className="w-full max-w-sm">
      <EmployeePicker
        id={id}
        selected={null}
        isDisabled={isDisabled}
        placeholder={isFirstChoice ? undefined : t("someoneElse")}
        onSelect={(employee) => onResolve({ employee_id: employee.id })}
      />
    </div>
  );
}

function TypeChoice({ types, isDisabled, onResolve }: FixProps & { types: RequestType[] }) {
  const typeLabel = useTranslations("requestType");
  return (
    <div className="flex flex-wrap gap-2">
      {types.map((type) => (
        <Button key={type} type="button" variant="outline" size="sm" disabled={isDisabled} onClick={() => onResolve({ request_type: type })}>
          {typeLabel(type)}
        </Button>
      ))}
    </div>
  );
}

function RoleChoice({ roles, isDisabled, onResolve }: FixProps & { roles: JobRole[] }) {
  const t = useTranslations("agentRun");
  return (
    <Select
      value=""
      disabled={isDisabled}
      onValueChange={(name) => onResolve({ to_role: roles.find((role) => formatJobRole(role) === name) })}
    >
      <SelectTrigger className="w-full max-w-sm bg-card" aria-label={t("newRole")}>
        <SelectValue placeholder={t("rolePlaceholder")} />
      </SelectTrigger>
      <SelectContent>
        <SelectGroup>
          {roles.map((role) => (
            <SelectItem key={formatJobRole(role)} value={formatJobRole(role)}>
              {formatJobRole(role)}
            </SelectItem>
          ))}
        </SelectGroup>
      </SelectContent>
    </Select>
  );
}

function RetryCheck({ isDisabled, onResolve }: FixProps) {
  const t = useTranslations("agentRun");
  return (
    <Button type="button" variant="outline" size="sm" className="self-start" disabled={isDisabled} onClick={() => onResolve({})}>
      <RotateCw data-icon="inline-start" />
      {t("retryCheck")}
    </Button>
  );
}

function FixControls({ clarification, ...props }: FixProps & { clarification: AgentClarification }) {
  const { code, employee_options, role_options } = clarification;
  switch (code) {
    case "EMPLOYEE_AMBIGUOUS":
    case "EMPLOYEE_MISMATCH":
    case "EMPLOYEE_NOT_FOUND":
      return (
        <>
          {employee_options.length > 0 && <EmployeeChoice employees={employee_options} {...props} />}
          <SomeoneElse isFirstChoice={employee_options.length === 0} {...props} />
        </>
      );
    case "EMPLOYEE_TERMINATED":
      return (
        <>
          <TypeChoice types={TYPES_AFTER_LEAVING} {...props} />
          <SomeoneElse isFirstChoice={false} {...props} />
        </>
      );
    case "REQUEST_TYPE_UNCLEAR":
      return <TypeChoice types={ALL_TYPES} {...props} />;
    case "ROLE_UNCLEAR":
      return <RoleChoice roles={role_options} {...props} />;
    case "CHECK_FAILED":
      return <RetryCheck {...props} />;
    default:
      return null;
  }
}

/** What is missing for one person, and the controls to add it on the spot. The person decides, never the agent. */
export function RunItemFix({ item, ...props }: FixProps & { item: AgentRunItem }) {
  if (!item.clarification) return null;
  return (
    <div className="flex flex-col gap-3 rounded-md bg-warning/10 p-3 text-sm">
      <ClarificationText clarification={item.clarification} />
      <FixControls clarification={item.clarification} {...props} />
    </div>
  );
}
