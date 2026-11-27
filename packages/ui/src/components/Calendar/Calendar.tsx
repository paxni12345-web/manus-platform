"use client";

import { useState, type KeyboardEvent } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface CalendarProps {
  value?: Date | null;
  defaultValue?: Date | null;
  onChange?: (date: Date) => void;
  month?: Date;
  onMonthChange?: (month: Date) => void;
  locale?: string;
  minDate?: Date;
  maxDate?: Date;
  isDateDisabled?: (date: Date) => boolean;
  className?: string;
}

const EN_MONTHS = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
] as const;

const TH_MONTHS = [
  "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
  "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม",
] as const;

const EN_WEEKDAYS = ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"] as const;
const TH_WEEKDAYS = ["อา", "จ", "อ", "พ", "พฤ", "ศ", "ส"] as const;

function isSameDay(a: Date | null | undefined, b: Date): boolean {
  if (!a) return false;
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

function startOfDay(d: Date): number {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
}

export function formatCalendarYear(year: number, locale: string): string {
  return locale.startsWith("th") ? `พ.ศ. ${year + 543}` : String(year);
}

/**
 * Accessible calendar grid supporting Buddhist Era (พ.ศ., +543) in Thai locale and CE in English.
 */
export function Calendar({
  value,
  defaultValue = null,
  onChange,
  month,
  onMonthChange,
  locale = "en",
  minDate,
  maxDate,
  isDateDisabled,
  className,
}: CalendarProps) {
  const isThai = locale.startsWith("th");
  const initialDate = value ?? defaultValue ?? new Date();
  const [selected, setSelected] = useControllable<Date | null>({
    value,
    defaultValue,
    onChange: (next) => {
      if (next) onChange?.(next);
    },
  });

  const [internalMonth, setInternalMonth] = useState(
    () => new Date(initialDate.getFullYear(), initialDate.getMonth(), 1),
  );
  const viewMonth = month ?? internalMonth;

  const setViewMonth = (next: Date) => {
    if (month === undefined) setInternalMonth(next);
    onMonthChange?.(next);
  };

  const year = viewMonth.getFullYear();
  const monthIdx = viewMonth.getMonth();
  const months = isThai ? TH_MONTHS : EN_MONTHS;
  const weekdays = isThai ? TH_WEEKDAYS : EN_WEEKDAYS;
  const monthName = months[monthIdx] ?? "";
  const headerLabel = `${monthName} ${formatCalendarYear(year, locale)}`;

  const firstWeekday = new Date(year, monthIdx, 1).getDay();
  const daysInMonth = new Date(year, monthIdx + 1, 0).getDate();

  const cells: Array<Date | null> = [];
  for (let i = 0; i < firstWeekday; i++) cells.push(null);
  for (let d = 1; d <= daysInMonth; d++) cells.push(new Date(year, monthIdx, d));
  while (cells.length % 7 !== 0) cells.push(null);

  const weeks: Array<Array<Date | null>> = [];
  for (let i = 0; i < cells.length; i += 7) {
    weeks.push(cells.slice(i, i + 7));
  }

  const isDisabled = (d: Date): boolean => {
    const t = startOfDay(d);
    if (minDate && t < startOfDay(minDate)) return true;
    if (maxDate && t > startOfDay(maxDate)) return true;
    return isDateDisabled ? isDateDisabled(d) : false;
  };

  const handleGridKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const target = event.target as HTMLElement;
    const dayStr = target.dataset.date;
    if (!dayStr) return;
    const offsets: Record<string, number> = {
      ArrowLeft: -1,
      ArrowRight: 1,
      ArrowUp: -7,
      ArrowDown: 7,
    };
    const offset = offsets[event.key];
    if (offset === undefined) return;
    event.preventDefault();
    const current = new Date(dayStr);
    const next = new Date(current.getFullYear(), current.getMonth(), current.getDate() + offset);
    if (next.getMonth() !== monthIdx) {
      setViewMonth(new Date(next.getFullYear(), next.getMonth(), 1));
    }
    const iso = `${next.getFullYear()}-${String(next.getMonth() + 1).padStart(2, "0")}-${String(next.getDate()).padStart(2, "0")}`;
    requestAnimationFrame(() => {
      const btn = target.closest('[role="grid"]')?.querySelector<HTMLButtonElement>(`button[data-date="${iso}"]`);
      btn?.focus();
    });
  };

  return (
    <div
      className={cn(
        "w-72 rounded-lg border border-border bg-surface-elevated p-3 font-sans text-text shadow-panel",
        className,
      )}
    >
      <div className="mb-2 flex items-center justify-between gap-2">
        <button
          type="button"
          aria-label={isThai ? "เดือนก่อนหน้า" : "Previous month"}
          onClick={() => setViewMonth(new Date(year, monthIdx - 1, 1))}
          className={cn("rounded-md p-1.5 text-text-muted hover:bg-surface hover:text-text", focusRingClass)}
        >
          <ChevronLeft className="h-4 w-4" aria-hidden="true" />
        </button>
        <div className="text-sm font-semibold" aria-live="polite">
          {headerLabel}
        </div>
        <button
          type="button"
          aria-label={isThai ? "เดือนถัดไป" : "Next month"}
          onClick={() => setViewMonth(new Date(year, monthIdx + 1, 1))}
          className={cn("rounded-md p-1.5 text-text-muted hover:bg-surface hover:text-text", focusRingClass)}
        >
          <ChevronRight className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <div role="grid" aria-label={headerLabel} onKeyDown={handleGridKeyDown}>
        <div role="row" className="grid grid-cols-7 text-center text-xs text-text-muted mb-1">
          {weekdays.map((wd) => (
            <div key={wd} role="columnheader" className="py-1 font-medium">
              {wd}
            </div>
          ))}
        </div>
        {weeks.map((week, wIdx) => (
          <div key={wIdx} role="row" className="grid grid-cols-7 gap-0.5">
            {week.map((day, dIdx) => {
              if (!day) {
                return <div key={dIdx} role="gridcell" className="h-9 w-9" />;
              }
              const disabled = isDisabled(day);
              const isSel = isSameDay(selected, day);
              const iso = `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`;
              const ariaLabel = `${day.getDate()} ${monthName} ${formatCalendarYear(day.getFullYear(), locale)}`;
              return (
                <div
                  key={iso}
                  role="gridcell"
                  aria-selected={isSel}
                  className="flex items-center justify-center"
                >
                  <button
                    type="button"
                    data-date={iso}
                    disabled={disabled}
                    aria-label={ariaLabel}
                    aria-pressed={isSel}
                    onClick={() => setSelected(day)}
                    className={cn(
                      "h-9 w-9 rounded-md text-sm transition-colors",
                      isSel
                        ? "bg-primary text-primary-foreground font-semibold"
                        : "hover:bg-surface text-text",
                      disabled && "opacity-40 cursor-not-allowed hover:bg-transparent",
                      focusRingClass,
                    )}
                  >
                    {day.getDate()}
                  </button>
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}
