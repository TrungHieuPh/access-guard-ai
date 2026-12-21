import { Search } from "lucide-react";
import type { ComponentProps } from "react";

import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

/** Same limit as MAX_SEARCH_LENGTH in apps/api/app/schemas/page.py. */
const SEARCH_MAX_LENGTH = 100;

type SearchInputProps = Omit<ComponentProps<typeof Input>, "value" | "onChange" | "type" | "placeholder"> & {
  value: string;
  onValueChange: (value: string) => void;
  placeholder: string;
};

export function SearchInput({ value, onValueChange, placeholder, className, ...props }: SearchInputProps) {
  return (
    <div className={cn("relative w-full max-w-sm", className)}>
      <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden />
      <Input
        type="search"
        className="pl-9"
        value={value}
        maxLength={SEARCH_MAX_LENGTH}
        placeholder={placeholder}
        aria-label={placeholder}
        onChange={(event) => onValueChange(event.target.value)}
        {...props}
      />
    </div>
  );
}
