"use client";

import type { ReactNode } from "react";
import { TrendingDown, TrendingUp, Minus } from "lucide-react";
import { Badge } from "@agent/ui";

export interface StatCardProps {
  label: string;
  value: string | number | null | undefined;
  trend?: number | null;
  trendLabel?: string;
  icon?: ReactNode;
  variant?: "default" | "danger" | "warning" | "success";
}

export function StatCard({
  label,
  value,
  trend,
  trendLabel = "vs prev",
  icon,
  variant = "default",
}: StatCardProps) {
  const displayValue =
    value === null || value === undefined || value === "" ? "—" : String(value);

  const hasTrend = typeof trend === "number" && !Number.isNaN(trend);
  const trendVariant = !hasTrend
    ? "neutral"
    : trend > 0
      ? variant === "danger"
        ? "danger"
        : "success"
      : trend < 0
        ? variant === "danger"
          ? "success"
          : "danger"
        : "neutral";

  const TrendIcon = !hasTrend || trend === 0 ? Minus : trend > 0 ? TrendingUp : TrendingDown;

  return (
    <div className="rounded-lg border border-border bg-surface-elevated p-4 shadow-panel">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wide text-text-muted">
          {label}
        </span>
        {icon ? <span className="text-text-muted">{icon}</span> : null}
      </div>
      <div className="mt-2 flex items-baseline justify-between gap-3">
        <span className="text-2xl font-semibold tabular-nums text-text">
          {displayValue}
        </span>
        {hasTrend ? (
          <Badge variant={trendVariant} size="sm" icon={<TrendIcon className="h-3 w-3" />}>
            {trend > 0 ? `+${trend.toFixed(1)}%` : `${trend.toFixed(1)}%`} {trendLabel}
          </Badge>
        ) : null}
      </div>
    </div>
  );
}
