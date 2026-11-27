"use client";

import { useEffect, useRef, useState, type ChangeEvent, type KeyboardEvent } from "react";
import { Calendar as CalendarIcon } from "lucide-react";
import { mergeAriaIds, useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";
import { Calendar } from "../Calendar";

export interface DatePickerProps {
  value?: Date | null;
  defaultValue?: Date | null;
  onChange?: (date: Date | null) => void;
  label?: string;
  placeholder?: string;
  locale?: string;
  error?: string;
  invalidFormatMessage?: string;
  disabled?: boolean;
  id?: string;
  className?: string;
}

function formatIsoDate(date: Date | null | undefined): string {
  if (!date) return "";
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function parseIsoDate(raw: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw.trim());
  if (!match) return null;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const candidate = new Date(year, month - 1, day);
  if (
    candidate.getFullYear() !== year ||
    candidate.getMonth() !== month - 1 ||
    candidate.getDate() !== day
  ) {
    return null;
  }
  return candidate;
}

/**
 * Date input paired with a Calendar popup and inline format validation.
 */
export function DatePicker({
  value,
  defaultValue = null,
  onChange,
  label,
  placeholder = "YYYY-MM-DD",
  locale = "en",
  error,
  invalidFormatMessage = "Invalid date format. Use YYYY-MM-DD.",
  disabled = false,
  id,
  className,
}: DatePickerProps) {
  const inputId = useStableId("datepicker", id);
  const errorId = `${inputId}-error`;
  const containerRef = useRef<HTMLDivElement>(null);

  const [selected, setSelected] = useControllable<Date | null>({
    value,
    defaultValue,
    onChange,
  });

  const [inputText, setInputText] = useState(() => formatIsoDate(selected));
  const [formatError, setFormatError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (value !== undefined) {
      setInputText(formatIsoDate(value));
      setFormatError(null);
    }
  }, [value]);

  useEffect(() => {
    if (!open) return;
    const handleOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [open]);

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    const raw = event.target.value;
    setInputText(raw);
    if (raw.trim() === "") {
      setFormatError(null);
      setSelected(null);
      return;
    }
    const parsed = parseIsoDate(raw);
    if (parsed) {
      setFormatError(null);
      setSelected(parsed);
    } else {
      setFormatError(invalidFormatMessage);
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === "Escape" && open) {
      event.stopPropagation();
      setOpen(false);
    }
  };

  const activeError = error ?? formatError;

  return (
    <div
      ref={containerRef}
      onKeyDown={handleKeyDown}
      className={cn("relative inline-flex flex-col gap-1 font-sans w-64", className)}
    >
      {label && (
        <label htmlFor={inputId} className="text-sm font-medium text-text">
          {label}
        </label>
      )}
      <div className="relative flex items-center">
        <input
          id={inputId}
          type="text"
          value={inputText}
          placeholder={placeholder}
          disabled={disabled}
          aria-invalid={activeError ? true : undefined}
          aria-describedby={mergeAriaIds(activeError ? errorId : undefined)}
          onChange={handleInputChange}
          className={cn(
            "w-full rounded-md border bg-bg px-3 py-2 pr-9 text-sm text-text placeholder:text-text-muted",
            activeError ? "border-danger" : "border-border",
            disabled && "opacity-50 cursor-not-allowed",
            focusRingClass,
          )}
        />
        <button
          type="button"
          disabled={disabled}
          aria-label="Open calendar"
          aria-expanded={open}
          onClick={() => setOpen((prev) => !prev)}
          className={cn(
            "absolute right-1.5 rounded p-1 text-text-muted hover:bg-surface hover:text-text",
            focusRingClass,
          )}
        >
          <CalendarIcon className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      {activeError && (
        <p id={errorId} role="alert" className="text-xs text-danger">
          {activeError}
        </p>
      )}
      {open && (
        <div role="dialog" aria-label="Choose date" className="absolute top-full left-0 z-50 mt-1">
          <Calendar
            locale={locale}
            value={selected}
            onChange={(date) => {
              setSelected(date);
              setInputText(formatIsoDate(date));
              setFormatError(null);
              setOpen(false);
            }}
          />
        </div>
      )}
    </div>
  );
}
