import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";
import { Loader2Icon } from "lucide-react";
import { Slot } from "radix-ui";

import { cn } from "@/lib/utils";

/**
 * Button on the Beacon DS V2 shape (radius, sizes, focus ring, loading state) with flat fills:
 * this project uses no gradients, and the primary action is solid blue (`--bc-color-brand-azure`).
 * Each variant carries its own disabled look, and `loading` swaps the label for a centred
 * spinner while the label keeps its space, so nothing in the button moves.
 */
const FILL_DISABLED = "disabled:bg-bc-disabled disabled:text-bc-disabled-text disabled:shadow-none";
const PRIMARY = `border-0 bg-bc-azure text-white shadow-bc-sm hover:bg-bc-azure/90 ${FILL_DISABLED}`;
const SECONDARY =
  "border-[1.5px] border-bc-action-surface bg-bc-surface text-bc-midnight [--bc-btn-icon:var(--bc-color-brand-azure)] hover:border-bc-azure hover:bg-bc-background disabled:border-bc-disabled disabled:bg-bc-surface disabled:text-bc-disabled-text";
const TERTIARY =
  "border-0 bg-transparent text-bc-azure hover:bg-bc-background hover:text-bc-deep-ocean disabled:bg-transparent disabled:text-bc-disabled-text";
const SUCCESS = `border-0 bg-bc-success text-white shadow-bc-sm hover:bg-bc-success-text ${FILL_DISABLED}`;
const DESTRUCTIVE = `border-0 bg-bc-error text-white shadow-bc-sm hover:bg-bc-error-text ${FILL_DISABLED}`;
const LINK =
  "h-auto rounded-none border-0 bg-transparent p-0 text-bc-azure underline-offset-4 hover:text-bc-deep-ocean hover:underline disabled:text-bc-disabled-text";

// An outline button's icon takes the brand blue (`--bc-btn-icon`); every other icon follows the label.
const buttonVariants = cva(
  "group/button relative inline-flex shrink-0 cursor-pointer items-center justify-center gap-2 rounded-bc-md font-semibold whitespace-nowrap transition-[background-color,border-color,color,box-shadow,transform] duration-200 ease-bc outline-none select-none focus-visible:shadow-bc-focus active:translate-y-px disabled:pointer-events-none data-[loading=true]:pointer-events-none aria-invalid:border-bc-error [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4 [:where(&)_svg]:text-[var(--bc-btn-icon,currentColor)] disabled:[--bc-btn-icon:currentColor]",
  {
    variants: {
      variant: {
        default: PRIMARY,
        primary: PRIMARY,
        secondary: SECONDARY,
        outline: SECONDARY,
        ghost: TERTIARY,
        tertiary: TERTIARY,
        success: SUCCESS,
        destructive: DESTRUCTIVE,
        link: LINK,
      },
      size: {
        default: "h-11 px-5 text-sm",
        sm: "h-9 rounded-bc-sm px-4 text-[13px] [&_svg:not([class*='size-'])]:size-4",
        lg: "h-12 px-6 text-base [&_svg:not([class*='size-'])]:size-5",
        xs: "h-8 gap-1.5 rounded-bc-sm px-3 text-xs [&_svg:not([class*='size-'])]:size-3.5",
        icon: "size-11",
        "icon-sm": "size-9 rounded-bc-sm",
        "icon-xs": "size-8 rounded-bc-sm [&_svg:not([class*='size-'])]:size-3.5",
        "icon-lg": "size-12 [&_svg:not([class*='size-'])]:size-5",
        pill: "h-14 gap-2.5 rounded-bc-pill px-8 text-base [&_svg:not([class*='size-'])]:size-5",
        "pill-sm": "h-9 rounded-bc-pill px-[18px] text-[13px]",
        "pill-md": "h-10 rounded-bc-pill px-[26px] text-[15px]",
        "pill-lg": "h-12 rounded-bc-pill px-[30px] text-base [&_svg:not([class*='size-'])]:size-5",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
);

interface ButtonProps extends React.ComponentProps<"button">, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
  /** Swaps the label for a centred spinner (nothing moves) and blocks interaction. */
  loading?: boolean;
}

function Button({
  className,
  variant = "default",
  size = "default",
  asChild = false,
  loading = false,
  disabled,
  children,
  ...props
}: ButtonProps) {
  const Comp = asChild ? Slot.Root : "button";

  // Slot requires exactly one child, so the spinner is only added to a real
  // <button>; an `asChild` link keeps its own content. The label goes fully
  // transparent (not removed) and the spinner sits alone in the middle: nothing
  // moves, the width holds, and the name is still read out.
  const content =
    loading && !asChild ? (
      <>
        <span className="inline-flex items-center gap-[inherit] opacity-0">{children}</span>
        <Loader2Icon className="absolute size-[1.25em] animate-spin" aria-hidden />
      </>
    ) : (
      children
    );

  return (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      data-loading={loading || undefined}
      aria-busy={loading || undefined}
      disabled={asChild ? undefined : disabled || loading}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    >
      {content}
    </Comp>
  );
}

export { Button, buttonVariants, type ButtonProps };
