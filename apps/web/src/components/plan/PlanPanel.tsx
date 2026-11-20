/**
 * Live execution plan panel displaying TodoItem rows and overall completion progress.
 *
 * Purpose: Render plan_updated state from task-store (or props) with accessible progress tracking.
 * Constraints: Zero `any`, supports compact/collapsible modes for ChatPanel mini view, < 130 LOC.
 */

"use client";

import type { Plan } from "@agent/contracts";
import { clsx } from "clsx";
import { ChevronDown, ChevronUp, ListTodo } from "lucide-react";
import { useId, useState } from "react";
import { twMerge } from "tailwind-merge";

import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { TodoItemRow } from "./TodoItemRow";

export interface PlanPanelProps {
  readonly plan?: Plan | null;
  readonly locale?: Locale;
  readonly collapsible?: boolean;
  readonly defaultExpanded?: boolean;
  readonly compact?: boolean;
  readonly className?: string;
}

/** Live execution plan checklist with overall done/total progress bar and localized states. */
export function PlanPanel({
  plan: planProp,
  locale: localeProp,
  collapsible = false,
  defaultExpanded = true,
  compact = false,
  className,
}: PlanPanelProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const storePlan = useTaskStore((state) => state.execution.plan);

  const [expanded, setExpanded] = useState(defaultExpanded);
  const headingId = useId();
  const listId = useId();

  const locale = localeProp ?? storeLocale;
  const resolvedPlan = planProp !== undefined ? planProp : storePlan;
  const items = resolvedPlan?.items ?? [];

  const totalCount = items.length;
  const doneCount = items.filter((item) => item.status === "done").length;
  const progressPct = totalCount > 0 ? Math.round((doneCount / totalCount) * 100) : 0;
  const progressLabel = t("plan.progress", locale, { done: doneCount, total: totalCount });
  const title = t("plan.title", locale);
  const isComplete = totalCount > 0 && doneCount === totalCount;

  return (
    <section
      aria-labelledby={headingId}
      className={twMerge(
        clsx(
          "rounded-lg border border-border bg-surface text-text",
          compact ? "p-2.5 space-y-2" : "p-3.5 space-y-3",
          className,
        ),
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <ListTodo className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
          <h2 id={headingId} className="truncate text-sm font-semibold text-text">
            {title}
          </h2>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <span
            data-testid="plan-progress-count"
            className="rounded-full border border-border bg-surface-elevated px-2 py-0.5 font-mono text-xs font-medium text-text-muted"
          >
            {progressLabel}
          </span>
          {collapsible && (
            <button
              type="button"
              aria-expanded={expanded}
              aria-controls={listId}
              aria-label={expanded ? t("common.showLess", locale) : t("common.showMore", locale)}
              onClick={() => setExpanded((prev) => !prev)}
              className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-border text-text-muted hover:bg-surface-elevated hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {expanded ? (
                <ChevronUp className="h-4 w-4" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          )}
        </div>
      </div>

      {totalCount > 0 && (
        <div
          role="progressbar"
          aria-label={title}
          aria-valuemin={0}
          aria-valuemax={totalCount}
          aria-valuenow={doneCount}
          className="h-1.5 w-full overflow-hidden rounded-full bg-surface-elevated"
        >
          <div
            data-testid="plan-progress-fill"
            className={clsx(
              "h-full rounded-full transition-all duration-300",
              isComplete ? "bg-success" : "bg-primary",
            )}
            style={{ width: `${progressPct}%` }}
          />
        </div>
      )}

      {(!collapsible || expanded) && (
        <div id={listId}>
          {items.length === 0 ? (
            <p className="py-2 text-center text-xs text-text-muted">{t("plan.empty", locale)}</p>
          ) : (
            <ol className="space-y-1.5" aria-label={title}>
              {items.map((item, index) => (
                <TodoItemRow key={item.id} item={item} index={index} locale={locale} />
              ))}
            </ol>
          )}
        </div>
      )}
    </section>
  );
}
