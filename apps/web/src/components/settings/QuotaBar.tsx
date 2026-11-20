/**
 * Monthly quota progress bar displaying plan limits, concurrent tasks, and 80%/95% alerts.
 *
 * Purpose: Render accessible monthly budget meter for Usage page and account summaries.
 * Constraints: Zero `any`, accurate percentage math + ARIA progressbar/status/alert roles, < 170 LOC.
 */

"use client";

import type { Money, QuotaState } from "@agent/contracts";
import { clsx } from "clsx";
import { AlertTriangle, Cpu, Gauge } from "lucide-react";
import { twMerge } from "tailwind-merge";

import type { Locale } from "@/i18n/config";
import { formatMoney } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useAuthStore } from "@/stores/auth-store";
import { useUiStore } from "@/stores/ui-store";

export type QuotaLevel = "normal" | "warning" | "critical";

export interface QuotaBarProps {
  readonly quota?: QuotaState | null;
  readonly usedUsd?: Money | number;
  readonly limitUsd?: Money | number;
  readonly planName?: string;
  readonly activeTasks?: number;
  readonly maxConcurrentTasks?: number;
  readonly locale?: Locale;
  readonly className?: string;
}

const LEVEL_STYLES: Readonly<
  Record<QuotaLevel, { bar: string; text: string; pill: string; banner: string }>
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

function parseNonNegative(value: Money | number | undefined, fallback = 0): number {
  if (value === undefined) return fallback;
  const parsed = typeof value === "number" ? value : Number.parseFloat(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : fallback;
}

function resolveQuotaLevel(pct: number): QuotaLevel {
  if (pct + 1e-9 >= 95) return "critical";
  if (pct + 1e-9 >= 80) return "warning";
  return "normal";
}

/** Accessible monthly quota bar with 80% amber and 95% red threshold warnings. */
export function QuotaBar({
  quota: quotaProp,
  usedUsd: usedProp,
  limitUsd: limitProp,
  planName: planProp,
  activeTasks: activeProp,
  maxConcurrentTasks: maxConcurrentProp,
  locale: localeProp,
  className,
}: QuotaBarProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const storeQuota = useAuthStore((state) => state.quota);

  const locale = localeProp ?? storeLocale;
  const quota = quotaProp !== undefined ? quotaProp : storeQuota;

  const used = parseNonNegative(usedProp ?? quota?.monthly_used_usd, 0);
  const limit = parseNonNegative(limitProp ?? quota?.monthly_limit_usd, 0);
  const planName = planProp ?? quota?.plan_name;
  const activeTasks = activeProp ?? quota?.active_tasks;
  const maxConcurrent = maxConcurrentProp ?? quota?.max_concurrent_tasks;

  const rawPct = limit > 0 ? (used / limit) * 100 : 0;
  const wholePct = Math.max(0, Math.floor(rawPct + 1e-9));
  const roundedPctLabel = Number.isInteger(Math.round(rawPct * 10) / 10)
    ? `${Math.round(rawPct)}%`
    : `${(Math.round(rawPct * 10) / 10).toFixed(1)}%`;
  const barWidthPct = Math.min(100, Math.max(0, Math.round(rawPct)));
  const level = resolveQuotaLevel(rawPct);
  const styles = LEVEL_STYLES[level];
  const usedFormatted = formatMoney(used, locale);
  const limitFormatted = formatMoney(limit, locale);

  const warningText =
    level === "normal"
      ? null
      : rawPct + 1e-9 >= 100
        ? t("task.budget.exceeded", locale)
        : level === "critical"
          ? t("task.budget.warning95", locale, { pct: wholePct, spent: usedFormatted, limit: limitFormatted })
          : t("task.budget.warning80", locale, { pct: wholePct, spent: usedFormatted, limit: limitFormatted });

  return (
    <section
      aria-label={t("settings.usage.monthlyQuota", locale)}
      data-quota-level={level}
      className={twMerge(
        clsx("space-y-3 rounded-lg border border-border bg-surface p-4 text-text", className),
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Gauge className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-text">
            {t("settings.usage.monthlyQuota", locale)}
          </h2>
          {planName && (
            <span className="rounded-full border border-border bg-surface-elevated px-2 py-0.5 text-xs font-medium capitalize text-text-muted">
              {t("settings.usage.plan", locale)}: {planName}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <span className={clsx("font-mono text-sm font-semibold", styles.text)}>
            {usedFormatted} / {limitFormatted}
          </span>
          <span
            data-testid="quota-percent-badge"
            className={clsx("rounded-full border px-2 py-0.5 font-mono text-xs font-semibold", styles.pill)}
          >
            {roundedPctLabel}
          </span>
        </div>
      </div>

      <div
        role="progressbar"
        aria-label={t("settings.usage.monthlyQuota", locale)}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={barWidthPct}
        className="h-2.5 w-full overflow-hidden rounded-full bg-surface-elevated"
      >
        <div
          data-testid="quota-progress-fill"
          className={clsx("h-full rounded-full transition-all duration-300", styles.bar)}
          style={{ width: `${barWidthPct}%` }}
        />
      </div>

      {activeTasks !== undefined && maxConcurrent !== undefined && (
        <div className="flex items-center gap-1.5 text-xs text-text-muted">
          <Cpu className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            {t("settings.usage.concurrentTasks", locale)}: {activeTasks} / {maxConcurrent}
          </span>
        </div>
      )}

      {warningText && (
        <div
          role={level === "critical" ? "alert" : "status"}
          className={clsx("flex items-start gap-2 rounded-md border px-3 py-2 text-xs font-medium", styles.banner)}
        >
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>{warningText}</span>
        </div>
      )}
    </section>
  );
}
