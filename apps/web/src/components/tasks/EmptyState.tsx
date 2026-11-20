/**
 * Empty task view displaying localized guidance and starter task examples that prefill prompts.
 *
 * Purpose: Help first-time or idle users start an autonomous task quickly from starter examples.
 * Constraints: Zero `any`, localized Thai/English labels, < 100 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Sparkles } from "lucide-react";

import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

const EXAMPLE_KEYS = ["research", "dataAnalysis", "webpage", "document"] as const;

export interface EmptyStateProps {
  readonly title?: string;
  readonly hint?: string;
  readonly onSelectExample?: (prompt: string) => void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Accessible empty state card with clickable starter task prompt examples. */
export function EmptyState({
  title,
  hint,
  onSelectExample,
  locale: localeProp,
  className,
}: EmptyStateProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = localeProp ?? storeLocale;

  return (
    <section
      aria-label={title ?? t("task.list.empty", locale)}
      className={clsx(
        "rounded-lg border border-dashed border-border bg-surface/60 p-6 text-center",
        className,
      )}
    >
      <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-primary/10 text-primary">
        <Sparkles className="h-5 w-5" aria-hidden="true" />
      </div>

      <h2 className="text-base font-semibold text-text">
        {title ?? t("task.list.empty", locale)}
      </h2>
      <p className="mx-auto mt-1 max-w-md text-xs text-text-muted">
        {hint ?? t("task.list.emptyHint", locale)}
      </p>

      <div className="mt-5 text-left">
        <p className="mb-2.5 text-xs font-medium text-text-muted">
          {t("home.examplesTitle", locale)}
        </p>
        <div className="grid gap-2 sm:grid-cols-2">
          {EXAMPLE_KEYS.map((key) => {
            const promptText = t(`home.examples.${key}`, locale);
            return (
              <button
                key={key}
                type="button"
                onClick={() => onSelectExample?.(promptText)}
                className="rounded-md border border-border bg-surface p-3 text-left text-xs text-text transition-colors hover:border-primary/50 hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                {promptText}
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
