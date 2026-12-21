"use client";

import { ChevronsUpDown } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";

import { EmployeeOptions, useEmployeeOptions } from "@/components/employee-options";
import { SearchInput } from "@/components/search-input";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import type { Employee } from "@/lib/types";
import { cn } from "@/lib/utils";

function useDescribeEmployee() {
  const t = useTranslations("requestForm");
  return (employee: Employee) => {
    const values = { name: employee.full_name, email: employee.email };
    return employee.status === "TERMINATED" ? t("terminatedEmployeeOption", values) : t("employeeOption", values);
  };
}

interface EmployeePickerProps {
  id: string;
  selected: Employee | null;
  isInvalid?: boolean;
  isDisabled?: boolean;
  placeholder?: string;
  onSelect: (employee: Employee) => void;
  onBlur?: () => void;
}

/** Finds one person among any number of employees: the API searches, only the first matches are loaded. */
export function EmployeePicker({ id, selected, isInvalid = false, isDisabled = false, placeholder, onSelect, onBlur }: EmployeePickerProps) {
  const t = useTranslations("requestForm");
  const describeEmployee = useDescribeEmployee();
  const [isOpen, setIsOpen] = useState(false);

  return (
    <Popover open={isOpen} onOpenChange={setIsOpen}>
      <PopoverTrigger asChild>
        <Button
          id={id}
          type="button"
          variant="outline"
          aria-invalid={isInvalid}
          disabled={isDisabled}
          onBlur={onBlur}
          className={cn("w-full justify-between bg-card font-normal", !selected && "text-muted-foreground")}
        >
          <span className="truncate">{selected ? describeEmployee(selected) : (placeholder ?? t("employeePlaceholder"))}</span>
          <ChevronsUpDown className="text-muted-foreground" aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-(--radix-popover-trigger-width) min-w-72">
        <EmployeeSearch
          selectedId={selected?.id}
          onSelect={(employee) => {
            onSelect(employee);
            setIsOpen(false);
          }}
        />
      </PopoverContent>
    </Popover>
  );
}

function EmployeeSearch({ selectedId, onSelect }: { selectedId?: string; onSelect: (employee: Employee) => void }) {
  const t = useTranslations("requestForm");
  const options = useEmployeeOptions(onSelect);
  return (
    <>
      <SearchInput
        className="max-w-none"
        value={options.list.searchText}
        placeholder={t("employeeSearch")}
        role="combobox"
        aria-expanded
        aria-controls={options.listId}
        aria-activedescendant={options.activeOptionId}
        onKeyDown={options.handleKeyDown}
        onValueChange={options.search}
      />
      <EmployeeOptions options={options} selectedId={selectedId} />
    </>
  );
}
