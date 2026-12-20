"use client";

import * as React from "react";

import { ChevronDown, ChevronLeft, ChevronRight, ChevronUp } from "lucide-react";
import { DayPicker } from "react-day-picker";
import { enUS, vi } from "react-day-picker/locale";

import { cn } from "@/lib/utils";

/** Vietnamese weekday labels, Sunday first (Date#getDay order). */
const VI_WEEKDAYS = ["CN", "T2", "T3", "T4", "T5", "T6", "T7"];

export type CalendarProps = React.ComponentProps<typeof DayPicker> & {
  /** App locale ("vi", "en", …): picks the month / weekday wording. */
  lang?: string;
};

const NAV_BUTTON =
  "inline-flex size-8 cursor-pointer items-center justify-center rounded-full text-bc-action transition-colors hover:bg-bc-action-surface disabled:cursor-not-allowed disabled:opacity-30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bc-action/40";

/**
 * Beacon's date picker grid — react-day-picker v9, styled with the DS tokens
 * (no react-day-picker stylesheet: every part is classed here). Monday first;
 * in Vietnamese the caption reads "Tháng 12, 2026" and weekdays T2 … CN, the
 * same as the hub's activity calendar.
 *
 * Put it in a `Popover` for a date field; pass `mode`, `selected`, `onSelect`
 * and `disabled` as react-day-picker documents.
 */
function Calendar({
  lang = "vi",
  className,
  classNames,
  formatters,
  labels,
  showOutsideDays = true,
  weekStartsOn = 1,
  components,
  ...props
}: CalendarProps) {
  const isVi = lang.toLowerCase().startsWith("vi");

  return (
    <DayPicker
      locale={isVi ? vi : enUS}
      weekStartsOn={weekStartsOn}
      showOutsideDays={showOutsideDays}
      className={cn("w-fit", className)}
      formatters={{
        ...(isVi
          ? {
              formatCaption: (month: Date) =>
                `Tháng ${month.getMonth() + 1}, ${month.getFullYear()}`,
              formatWeekdayName: (day: Date) => VI_WEEKDAYS[day.getDay()] ?? "",
            }
          : {}),
        ...formatters,
      }}
      labels={{
        ...(isVi ? { labelPrevious: () => "Tháng trước", labelNext: () => "Tháng sau" } : {}),
        ...labels,
      }}
      classNames={{
        root: "relative",
        months: "flex flex-col gap-4",
        month: "flex flex-col gap-2",
        nav: "absolute inset-x-0 top-0 flex h-8 items-center justify-between",
        button_previous: NAV_BUTTON,
        button_next: NAV_BUTTON,
        month_caption: "flex h-8 items-center justify-center px-10",
        caption_label: "text-[15px] font-bold text-bc-midnight",
        month_grid: "border-collapse",
        weekdays: "flex",
        weekday: "w-9 pb-1 text-center text-[12.5px] font-medium text-bc-midnight/55",
        week: "flex",
        day: "size-9 p-0 text-center",
        day_button:
          "inline-flex size-9 cursor-pointer items-center justify-center rounded-full border-2 border-transparent text-[14px] text-bc-midnight tabular-nums transition-colors hover:bg-bc-action-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bc-action/40",
        selected:
          "[&>button]:bg-bc-action [&>button]:font-bold [&>button]:text-white [&>button]:hover:bg-bc-action",
        today: "[&>button]:border-bc-action/50 [&>button]:font-bold",
        outside: "[&>button]:text-bc-midnight/30",
        disabled:
          "[&>button]:cursor-not-allowed [&>button]:text-bc-midnight/25 [&>button]:hover:bg-transparent",
        hidden: "invisible",
        ...classNames,
      }}
      components={{
        Chevron: ({ orientation, className: chevronClass }) => {
          const Icon =
            orientation === "left"
              ? ChevronLeft
              : orientation === "right"
                ? ChevronRight
                : orientation === "up"
                  ? ChevronUp
                  : ChevronDown;
          return <Icon className={cn("size-5", chevronClass)} strokeWidth={2.25} aria-hidden />;
        },
        ...components,
      }}
      {...props}
    />
  );
}

export { Calendar };
