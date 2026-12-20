import * as React from "react";

import { cn } from "@/lib/utils";

interface CardProps extends React.ComponentProps<"div"> {
  hover?: boolean;
  featured?: boolean;
  variant?: "default" | "tinted" | "outline";
}

function Card({ className, hover, featured, variant = "default", children, ...props }: CardProps) {
  if (featured) {
    return (
      <div
        data-slot="card"
        data-featured="true"
        className={cn(
          "rounded-[var(--radius-xl)] border-2 border-bc-azure bg-card shadow-(--beacon-shadow-md) transition-colors duration-200 ease-[var(--ease-out)]",
          hover && "hover:-translate-y-0.5 hover:shadow-(--beacon-shadow-lg)",
          className
        )}
        {...props}
      >
        {children}
      </div>
    );
  }

  return (
    <div
      data-slot="card"
      className={cn(
        "rounded-[var(--radius-lg)] text-card-foreground shadow-[var(--shadow-sm)] transition-colors duration-200 ease-[var(--ease-out)] p-0",
        variant === "default" && "bg-card",
        variant === "tinted" && "bg-[var(--bg-cyan-50)]",
        variant === "outline" && "bg-transparent shadow-[var(--shadow-xs)]",
        hover && "hover:-translate-y-0.5 hover:shadow-(--beacon-shadow-lg)",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

function CardHeader({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-header"
      className={cn("flex flex-col space-y-1.5 p-6", className)}
      {...props}
    />
  );
}

function CardTitle({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-title"
      className={cn("font-semibold leading-none tracking-tight", className)}
      {...props}
    />
  );
}

function CardDescription({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-description"
      className={cn("text-sm text-muted-foreground", className)}
      {...props}
    />
  );
}

function CardAction({ className, ...props }: React.ComponentProps<"div">) {
  return <div data-slot="card-action" className={cn("ml-auto", className)} {...props} />;
}

function CardContent({ className, ...props }: React.ComponentProps<"div">) {
  return <div data-slot="card-content" className={cn("p-6 pt-0", className)} {...props} />;
}

function CardFooter({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="card-footer"
      className={cn("flex items-center p-6 pt-0", className)}
      {...props}
    />
  );
}

export { Card, CardHeader, CardFooter, CardTitle, CardAction, CardDescription, CardContent };
