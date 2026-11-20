/**
 * Cost Guard meter displaying spent USD, steps, and elapsed/remaining time against task limits.
 *
 * Purpose: Monitor default Cost Guard ($1.00 / 80 steps / 30 min) with 80% amber and 95% red alerts.
 * Constraints: Zero `any`, accessible progressbar/status/alert roles, < 200 LOC.
 */

"use client";

import { DEFAULT_TASK_BUDGET, type BudgetWarningPayload, type Money } from "@agent/contracts";
import { clsx } from "clsx";
import { Activity, AlertTriangle, Clock, DollarSign } from "lucide-react";
import { useEffect, useState } from "react";
import { twMerge } from "tailwind-merge";

import type { Locale } from "@/i18n/config";
import { formatDuration, formatMoney, formatPercent } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export type BudgetLevel = "normal" | "warning" | "critical";

export interface BudgetMeterProps {
  readonly spentUsd?: Money | number;
  readonly maxUsd?: Money | number;
  readonly stepsUsed?: number;
  readonly maxSteps?: number;
  readonly elapsedSeconds?: number;
  readonly maxSeconds?: number;
  readonly budgetWarning?: BudgetWarningPayload | null;
  readonly locale?: Locale;
  readonly compact?: boolean;
  readonly className?: string;
}

const LEVEL_STYLES: Readonly<
  Record<BudgetLevel, { bar: string; text: string; pill: string; banner: string }>
> = {
  normal: {
    bar: "bg-primary",
    text: "text-text",
    pill: "border-border bg-surface-elevated text-text-muted",
    banner: "",
  },
  warning: {
    bar: "bg-warning",
    text: "text-warning",
    pill: "border-warning/40 bg-warning/10 text-warning",
    banner: "border-warning/40 bg-warning/10 text-warning",
  },
  critical: {
    bar: "bg-danger",
    text: "text-danger",
    pill: "border-danger/40 bg-danger/10 text-danger",
    banner: "border-danger/40 bg-danger/10 text-danger",
  },
};

function toNonNegativeNumber(value: Money | number | undefined, fallback = 0): number {
  if (value === undefined) return fallback;
  const parsed = typeof value === "number" ? value : Number.parseFloat(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : fallback;
}

function resolveBudgetLevel(pct: number): BudgetLevel {
  if (pct + 1e-9 >= 95) return "critical";
  if (pct + 1e-9 >= 80) return "warning";
  return "normal";
}

function computeStaticElapsed(createdAt?: string, finishedAt?: string | null): number {
  if (!createdAt || !finishedAt) return 0;
  const start = Date.parse(createdAt);
  const end = Date.parse(finishedAt);
  if (Number.isNaN(start) || Number.isNaN(end)) return 0;
  return Math.max(0, Math.floor((end - start) / 1000));
}

/** Task Cost Guard meter tracking USD spend, step count, and runtime with 80%/95% alerts. */
export function BudgetMeter({
  spentUsd: spentProp,
  maxUsd: maxUsdProp,
  stepsUsed: stepsProp,
  maxSteps: maxStepsProp,
  elapsedSeconds: elapsedProp,
  maxSeconds: maxSecondsProp,
  budgetWarning: warningProp,
  locale: localeProp,
  compact = false,
  className,
}: BudgetMeterProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const activeTask = useTaskStore((state) => state.activeTask);
  const storeWarning = useTaskStore((state) => state.execution.budgetWarning);
  const storeToolCalls = useTaskStore((state) => state.execution.toolCalls.length);
  const executionStatus = useTaskStore((state) => state.execution.status);

  const [liveElapsed, setLiveElapsed] = useState(0);

  useEffect(() => {
    if (elapsedProp !== undefined || !activeTask?.created_at || activeTask.finished_at) {
      setLiveElapsed(0);
      return;
    }
    const createdMs = Date.parse(activeTask.created_at);
    if (Number.isNaN(createdMs)) return;
    const syncElapsed = () => {
      setLiveElapsed(Math.max(0, Math.floor((Date.now() - createdMs) / 1000)));
    };
    syncElapsed();
    const isActive = executionStatus === "queued" || executionStatus === "running" || executionStatus === "waiting_user";
    if (!isActive) return;
    const timer = setInterval(syncElapsed, 1000);
    return () => clearInterval(timer);
  }, [elapsedProp, activeTask?.created_at, activeTask?.finished_at, executionStatus]);

  const locale = localeProp ?? storeLocale;
  const warning = warningProp !== undefined ? warningProp : storeWarning;
  const budget = activeTask?.budget ?? DEFAULT_TASK_BUDGET;

  const maxUsd = toNonNegativeNumber(maxUsdProp ?? warning?.limit_usd ?? budget.max_usd, 1);
  const storeSpent = Math.max(
    toNonNegativeNumber(activeTask?.spent_usd),
    toNonNegativeNumber(warning?.spent_usd),
  );
  const spentUsd = spentProp !== undefined ? toNonNegativeNumber(spentProp) : storeSpent;
  const maxSteps = Math.max(1, Math.round(toNonNegativeNumber(maxStepsProp ?? budget.max_steps, DEFAULT_TASK_BUDGET.max_steps)));
  const stepsUsed = Math.max(0, Math.round(stepsProp ?? Math.max(storeToolCalls, activeTask?.steps?.length ?? 0)));
  const maxSeconds = Math.max(1, Math.round(toNonNegativeNumber(maxSecondsProp ?? budget.max_seconds, DEFAULT_TASK_BUDGET.max_seconds)));
  const staticElapsed = computeStaticElapsed(activeTask?.created_at, activeTask?.finished_at);
  const elapsedSeconds = Math.max(0, Math.round(elapsedProp ?? (activeTask?.finished_at ? staticElapsed : liveElapsed)));
  const remainingSeconds = Math.max(0, maxSeconds - elapsedSeconds);

  const rawPct = Math.max(
    maxUsd > 0 ? (spentUsd / maxUsd) * 100 : 0,
    maxSteps > 0 ? (stepsUsed / maxSteps) * 100 : 0,
    maxSeconds > 0 ? (elapsedSeconds / maxSeconds) * 100 : 0,
    warning ? warning.pct : 0,
  );
  const displayPct = Math.max(0, Math.floor(rawPct + 1e-9));
  const barWidthPct = Math.min(100, displayPct);
  const level = resolveBudgetLevel(rawPct);
  const styles = LEVEL_STYLES[level];
  const spentFormatted = formatMoney(spentUsd, locale);
  const limitFormatted = formatMoney(maxUsd, locale);

  const warningText =
    level === "normal"
      ? null
      : rawPct + 1e-9 >= 100
        ? t("task.budget.exceeded", locale)
        : level === "critical"
          ? t("task.budget.warning95", locale, { pct: displayPct, spent: spentFormatted, limit: limitFormatted })
          : t("task.budget.warning80", locale, { pct: displayPct, spent: spentFormatted, limit: limitFormatted });

  return (
    <section
      aria-label={t("task.budget.title", locale)}
      data-budget-level={level}
      className={twMerge(
        clsx("rounded-lg border border-border bg-surface text-text", compact ? "p-2.5 space-y-2" : "p-3 space-y-2.5", className),
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold tracking-wide text-text-muted uppercase">
          {t("task.budget.title", locale)}
        </span>
        <div className="flex items-center gap-2">
          <span className={clsx("font-mono text-xs font-medium", styles.text)}>
            {t("task.budget.spent", locale, { spent: spentFormatted, limit: limitFormatted })}
          </span>
          <span className={clsx("rounded-full border px-1.5 py-0.5 font-mono text-[11px] font-semibold", styles.pill)}>
            {formatPercent(displayPct / 100, locale)}
          </span>
        </div>
      </div>

      <div
        role="progressbar"
        aria-label={t("task.budget.title", locale)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={barWidthPct}
        className="h-2 w-full overflow-hidden rounded-full bg-surface-elevated"
      >
        <div
          data-testid="budget-progress-fill"
          className={clsx("h-full rounded-full transition-all duration-300", styles.bar)}
          style={{ width: `${barWidthPct}%` }}
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-xs text-text-muted">
        <span className="inline-flex items-center gap-1 font-mono">
          <DollarSign className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{spentFormatted} / {limitFormatted}</span>
        </span>
        <span className="inline-flex items-center gap-1 font-mono">
          <Activity className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{t("task.budget.steps", locale, { count: stepsUsed, max: maxSteps })}</span>
        </span>
        <span
          className="inline-flex items-center gap-1 font-mono"
          aria-label={t("task.budget.time", locale, { seconds: remainingSeconds })}
        >
          <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{formatDuration(remainingSeconds, locale, "s")} / {formatDuration(maxSeconds, locale, "s")}</span>
        </span>
      </div>

      {warningText && (
        <div
          role={level === "critical" ? "alert" : "status"}
          className={clsx("flex items-start gap-2 rounded-md border px-2.5 py-1.5 text-xs font-medium", styles.banner)}
        >
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{warningText}</span>
        </div>
      )}

      {!compact && (
        <p className="text-[11px] text-text-muted">{t("task.budget.costGuardNote", locale)}</p>
      )}
    </section>
  );
}
