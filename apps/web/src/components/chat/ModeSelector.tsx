/**
 * Execution mode selector toggling between Fast ("fast") and Deep ("deep") agent modes.
 *
 * Purpose: Let users choose speed/cost vs deep multi-step planning with localized Cost Guard context.
 * Constraints: Zero `any`, WAI-ARIA radiogroup keyboard navigation, < 150 LOC.
 */

"use client";

import type { TaskMode } from "@agent/contracts";
import { clsx } from "clsx";
import { Layers, Zap } from "lucide-react";
import { useRef, useState, type KeyboardEvent } from "react";
import { twMerge } from "tailwind-merge";

import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface ModeSelectorProps {
  readonly value?: TaskMode;
  readonly defaultValue?: TaskMode;
  readonly onChange?: (mode: TaskMode) => void;
  readonly disabled?: boolean;
  readonly compact?: boolean;
  readonly locale?: Locale;
  readonly className?: string;
}

const MODES: readonly TaskMode[] = ["fast", "deep"] as const;

/** Accessible segmented radiogroup selector for Fast vs Deep task execution modes. */
export function ModeSelector({
  value,
  defaultValue = "fast",
  onChange,
  disabled = false,
  compact = false,
  locale: localeProp,
  className,
}: ModeSelectorProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = localeProp ?? storeLocale;
  const [uncontrolled, setUncontrolled] = useState<TaskMode>(defaultValue);
  const groupRef = useRef<HTMLDivElement>(null);

  const selectedMode = value ?? uncontrolled;

  const selectMode = (nextMode: TaskMode): void => {
    if (disabled || nextMode === selectedMode) return;
    if (value === undefined) setUncontrolled(nextMode);
    onChange?.(nextMode);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>, idx: number): void => {
    if (disabled) return;
    let nextIdx: number | null = null;
    if (event.key === "ArrowRight" || event.key === "ArrowDown") {
      nextIdx = (idx + 1) % MODES.length;
    } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
      nextIdx = (idx - 1 + MODES.length) % MODES.length;
    }
    if (nextIdx === null) return;
    event.preventDefault();
    const nextMode = MODES[nextIdx];
    if (!nextMode) return;
    selectMode(nextMode);
    const buttons = groupRef.current?.querySelectorAll<HTMLButtonElement>('[role="radio"]');
    buttons?.[nextIdx]?.focus();
  };

  return (
    <div className={twMerge(clsx("flex flex-col gap-1.5", className))}>
      <div
        ref={groupRef}
        role="radiogroup"
        aria-label={`${t("task.mode.fast", locale)} / ${t("task.mode.deep", locale)}`}
        className={clsx(
          "grid gap-2",
          compact ? "grid-cols-2" : "grid-cols-1 sm:grid-cols-2",
        )}
      >
        {MODES.map((mode, idx) => {
          const isSelected = selectedMode === mode;
          const Icon = mode === "fast" ? Zap : Layers;
          const label = t(`task.mode.${mode}`, locale);
          const desc = t(`task.mode.${mode}Desc`, locale);

          return (
            <button
              key={mode}
              type="button"
              role="radio"
              aria-checked={isSelected}
              tabIndex={isSelected ? 0 : -1}
              disabled={disabled}
              onClick={() => selectMode(mode)}
              onKeyDown={(e) => handleKeyDown(e, idx)}
              className={clsx(
                "flex items-start gap-2.5 rounded-lg border text-left transition-colors",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
                "disabled:pointer-events-none disabled:opacity-50",
                compact ? "px-2.5 py-1.5" : "p-3",
                isSelected
                  ? "border-primary bg-primary/10 text-text shadow-sm"
                  : "border-border bg-surface text-text-muted hover:bg-surface-elevated hover:text-text",
              )}
            >
              <Icon
                className={clsx(
                  "mt-0.5 h-4 w-4 shrink-0",
                  isSelected ? "text-primary" : "text-text-muted",
                )}
                aria-hidden="true"
              />
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-medium text-text">{label}</span>
                {!compact && (
                  <span className="mt-0.5 block text-xs leading-snug text-text-muted">
                    {desc}
                  </span>
                )}
              </span>
            </button>
          );
        })}
      </div>
      {!compact && (
        <p className="text-[11px] text-text-muted">{t("task.budget.costGuardNote", locale)}</p>
      )}
    </div>
  );
}
