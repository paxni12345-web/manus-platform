/**
 * Accessible daily and model/tool cost breakdown visualization with fallback HTML table.
 *
 * Purpose: Render SVG bar chart with descriptive aria-label plus screen-reader accessible data table.
 * Constraints: Zero `any`, handles loading/empty states, Thai/English localization, < 210 LOC.
 */

"use client";

import type { CostBreakdown, Money } from "@agent/contracts";
import { clsx } from "clsx";
import { BarChart3 } from "lucide-react";
import { twMerge } from "tailwind-merge";

import { Skeleton } from "@/components/ui/Skeleton";
import type { Locale } from "@/i18n/config";
import { formatMoney, formatNumber } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface DailyUsagePoint {
  readonly date: string;
  readonly costUsd: Money | number;
  readonly tokensIn?: number;
  readonly tokensOut?: number;
}

export interface UsageChartProps {
  readonly breakdown?: CostBreakdown | null;
  readonly daily?: readonly DailyUsagePoint[];
  readonly loading?: boolean;
  readonly locale?: Locale;
  readonly className?: string;
}

interface ChartBarRow {
  readonly key: string;
  readonly label: string;
  readonly category: string;
  readonly cost: number;
  readonly tokensIn?: number;
  readonly tokensOut?: number;
}

function toSafeAmount(value: Money | number | undefined): number {
  if (value === undefined) return 0;
  const parsed = typeof value === "number" ? value : Number.parseFloat(value);
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : 0;
}

function buildChartRows(
  breakdown: CostBreakdown | null | undefined,
  daily: readonly DailyUsagePoint[] | undefined,
  locale: Locale,
): ChartBarRow[] {
  if (daily && daily.length > 0) {
    return daily.map((pt) => ({
      key: `day-${pt.date}`,
      label: pt.date,
      category: locale === "th" ? "รายวัน" : "Daily",
      cost: toSafeAmount(pt.costUsd),
      tokensIn: pt.tokensIn,
      tokensOut: pt.tokensOut,
    }));
  }
  const rows: ChartBarRow[] = [];
  if (breakdown) {
    for (const [model, amount] of Object.entries(breakdown.per_model)) {
      rows.push({
        key: `model-${model}`,
        label: model,
        category: t("settings.usage.byModel", locale),
        cost: toSafeAmount(amount),
      });
    }
    for (const [tool, amount] of Object.entries(breakdown.per_tool)) {
      rows.push({
        key: `tool-${tool}`,
        label: tool,
        category: t("settings.usage.byTool", locale),
        cost: toSafeAmount(amount),
      });
    }
  }
  return rows;
}

/** Accessible bar chart and fallback data table for USD/token cost breakdown. */
export function UsageChart({
  breakdown,
  daily,
  loading = false,
  locale: localeProp,
  className,
}: UsageChartProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  if (loading) {
    return (
      <div
        aria-busy="true"
        aria-label={t("common.loading", locale)}
        className={twMerge(clsx("space-y-3 rounded-lg border border-border bg-surface p-4", className))}
      >
        <Skeleton variant="text" width="40%" />
        <Skeleton variant="rect" height={160} />
        <Skeleton variant="text" lines={3} />
      </div>
    );
  }

  const rows = buildChartRows(breakdown, daily, locale);
  const totalUsd = breakdown
    ? toSafeAmount(breakdown.total_usd)
    : rows.reduce((sum, item) => sum + item.cost, 0);

  if (rows.length === 0 && totalUsd === 0) {
    return (
      <section
        aria-label={t("settings.usage.costBreakdown", locale)}
        className={twMerge(
          clsx("rounded-lg border border-border bg-surface p-6 text-center text-sm text-text-muted", className),
        )}
      >
        {t("settings.usage.noData", locale)}
      </section>
    );
  }

  const maxCost = Math.max(...rows.map((r) => r.cost), 0.0001);
  const svgWidth = Math.max(320, rows.length * 64);
  const svgHeight = 140;
  const chartHeight = 104;
  const titleText = t("settings.usage.costBreakdown", locale);
  const chartSummaryLabel = `${titleText}: ${formatMoney(totalUsd, locale)}`;
  const hasTokenCols = rows.some((r) => r.tokensIn !== undefined || r.tokensOut !== undefined);

  return (
    <figure
      aria-label={titleText}
      className={twMerge(clsx("space-y-4 rounded-lg border border-border bg-surface p-4 text-text", className))}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BarChart3 className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
          <figcaption className="text-sm font-semibold text-text">{titleText}</figcaption>
        </div>

        <div className="flex flex-wrap items-center gap-3 font-mono text-xs text-text-muted">
          <span className="font-semibold text-text">{formatMoney(totalUsd, locale)}</span>
          {breakdown?.total_tokens_in !== undefined && (
            <span>IN: {formatNumber(breakdown.total_tokens_in, locale)}</span>
          )}
          {breakdown?.total_tokens_out !== undefined && (
            <span>OUT: {formatNumber(breakdown.total_tokens_out, locale)}</span>
          )}
        </div>
      </div>

      {rows.length > 0 && (
        <div className="overflow-x-auto">
          <svg
            role="img"
            aria-label={chartSummaryLabel}
            viewBox={`0 0 ${svgWidth} ${svgHeight}`}
            className="h-36 w-full min-w-[300px]"
          >
            {rows.map((row, index) => {
              const barWidth = Math.min(36, Math.max(18, svgWidth / rows.length - 16));
              const slotWidth = svgWidth / rows.length;
              const x = index * slotWidth + (slotWidth - barWidth) / 2;
              const barHeight = row.cost > 0 ? Math.max(4, (row.cost / maxCost) * chartHeight) : 2;
              const y = chartHeight - barHeight + 8;
              const labelShort = row.label.length > 10 ? `${row.label.slice(0, 9)}…` : row.label;
              return (
                <g key={row.key}>
                  <title>{`${row.label}: ${formatMoney(row.cost, locale)}`}</title>
                  <rect
                    x={x}
                    y={y}
                    width={barWidth}
                    height={barHeight}
                    rx={4}
                    className="fill-primary"
                  />
                  <text
                    x={x + barWidth / 2}
                    y={svgHeight - 8}
                    textAnchor="middle"
                    className="fill-current text-[10px] text-text-muted"
                  >
                    {labelShort}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs">
          <caption className="sr-only">{t("settings.usage.tableFallbackCaption", locale)}</caption>
          <thead>
            <tr className="border-b border-border text-text-muted">
              <th scope="col" className="py-1.5 pr-3 font-medium">
                {locale === "th" ? "รายการ" : "Item"}
              </th>
              <th scope="col" className="py-1.5 pr-3 font-medium">
                {locale === "th" ? "หมวดหมู่" : "Category"}
              </th>
              {hasTokenCols && (
                <th scope="col" className="py-1.5 pr-3 text-right font-medium">
                  Tokens
                </th>
              )}
              <th scope="col" className="py-1.5 text-right font-medium">
                USD
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.key} className="border-b border-border/60 last:border-b-0">
                <td className="py-1.5 pr-3 font-medium text-text">{row.label}</td>
                <td className="py-1.5 pr-3 text-text-muted">{row.category}</td>
                {hasTokenCols && (
                  <td className="py-1.5 pr-3 text-right font-mono text-text-muted">
                    {formatNumber((row.tokensIn ?? 0) + (row.tokensOut ?? 0), locale)}
                  </td>
                )}
                <td className="py-1.5 text-right font-mono text-text">
                  {formatMoney(row.cost, locale)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </figure>
  );
}
