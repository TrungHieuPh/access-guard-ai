import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";

import { cn } from "@/lib/utils";

/**
 * Beacon DS V2 badge — uses the surface + ink pair from `--bc-sem-chip-*`.
 * Modifiers `task1`, `medium`, … map 1:1 to `.badge-*` in beacon-components.css.
 */
const badgeVariants = cva(
  "group/badge inline-flex w-fit shrink-0 items-center justify-center gap-1 overflow-hidden rounded-bc-pill border border-transparent px-2.5 py-0.5 text-[10.5px] font-bold tracking-wide whitespace-nowrap transition-colors focus-visible:shadow-bc-focus has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 aria-invalid:border-bc-error [&>svg]:pointer-events-none [&>svg]:size-3!",
  {
    variants: {
      variant: {
        default: "bg-bc-primary text-white",
        secondary: "bg-bc-disabled text-bc-text-secondary",
        outline: "border-bc-border bg-bc-surface text-bc-text-secondary",
        ghost: "bg-transparent text-bc-text-secondary hover:bg-bc-background",
        link: "bg-transparent p-0 text-bc-primary underline-offset-4 hover:text-bc-deep-ocean hover:underline",
        /* Task & difficulty — V2 chips */
        task1: "bg-bc-background text-bc-action",
        task2: "bg-bc-info-surface text-bc-info",
        category: "bg-bc-disabled text-bc-text-secondary",
        easy: "bg-bc-success-surface text-bc-success",
        medium: "bg-bc-warning-surface text-bc-warning",
        hard: "bg-bc-error-surface text-bc-error",
        neutral: "bg-bc-disabled text-bc-text-secondary",
        /* State */
        success: "bg-bc-success-surface text-bc-success-text",
        warning: "bg-bc-warning-surface text-bc-warning-text",
        info: "bg-bc-info-surface text-bc-info-text",
        destructive: "bg-bc-error-surface text-bc-error-text",
        brand: "border-0 bg-bc-azure text-white",
        tag: "bg-bc-background text-bc-action",
      },
      size: {
        sm: "h-5 px-2 text-[11px]",
        md: "h-6 px-2.5 text-xs",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "sm",
    },
  }
);

function Badge({
  className,
  variant = "default",
  size = "sm",
  asChild = false,
  ...props
}: React.ComponentProps<"span"> & VariantProps<typeof badgeVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot.Root : "span";

  return (
    <Comp
      data-slot="badge"
      data-variant={variant}
      className={cn(badgeVariants({ variant, size }), className)}
      {...props}
    />
  );
}

export { Badge, badgeVariants };
