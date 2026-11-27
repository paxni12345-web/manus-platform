"use client";

import { useMemo } from "react";
import { cn } from "../../utils/cn";

export type TimelineStatus = "default" | "success" | "warning" | "danger" | "info";
export type TimelineOrder = "asc" | "desc";

export interface TimelineItem {
  id: string;
  title: string;
  timestamp: string | number | Date;
  displayTime?: string;
  description?: string;
  status?: TimelineStatus;
}

export interface TimelineProps {
  items: TimelineItem[];
  order?: TimelineOrder;
  sortByTimestamp?: boolean;
  ariaLabel?: string;
  className?: string;
}

const dotClasses: Record<TimelineStatus, string> = {
  default: "bg-border border-surface-elevated",
  success: "bg-success border-surface-elevated",
  warning: "bg-warning border-surface-elevated",
  danger: "bg-danger border-surface-elevated",
  info: "bg-info border-surface-elevated",
};

function toMillis(ts: string | number | Date): number {
  if (ts instanceof Date) return ts.getTime();
  if (typeof ts === "number") return ts;
  const parsed = Date.parse(ts);
  return Number.isNaN(parsed) ? 0 : parsed;
}

function formatTime(ts: string | number | Date): string {
  if (typeof ts === "string") return ts;
  const date = ts instanceof Date ? ts : new Date(ts);
  return Number.isNaN(date.getTime()) ? String(ts) : date.toISOString();
}

/**
 * Chronological event timeline with configurable ascending or descending ordering.
 */
export function Timeline({
  items,
  order = "asc",
  sortByTimestamp = true,
  ariaLabel = "Event timeline",
  className,
}: TimelineProps) {
  const orderedItems = useMemo(() => {
    if (!sortByTimestamp) {
      return order === "desc" ? [...items].reverse() : items;
    }
    return [...items].sort((a, b) => {
      const diff = toMillis(a.timestamp) - toMillis(b.timestamp);
      return order === "asc" ? diff : -diff;
    });
  }, [items, order, sortByTimestamp]);

  return (
    <ol aria-label={ariaLabel} className={cn("relative border-l border-border pl-6", className)}>
      {orderedItems.map((item) => {
        const status = item.status ?? "default";
        const isoTime = formatTime(item.timestamp);
        return (
          <li key={item.id} className="mb-6 last:mb-0">
            <span
              aria-hidden="true"
              className={cn(
                "absolute -left-2 mt-1.5 h-3.5 w-3.5 rounded-full border-2",
                dotClasses[status],
              )}
            />
            <div className="flex flex-col gap-1">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="text-sm font-semibold text-text">{item.title}</h3>
                <time dateTime={isoTime} className="text-xs tabular-nums text-text-muted">
                  {item.displayTime ?? isoTime}
                </time>
              </div>
              {item.description ? (
                <p className="text-sm leading-relaxed text-text-muted">{item.description}</p>
              ) : null}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
