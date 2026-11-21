/**
 * List of scheduled tasks with pause/resume, run-now, and delete actions.
 *
 * Purpose: Display schedules with human-readable cron descriptions and quick controls.
 */

"use client";

import { Pause, Play, Trash2, Zap } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/Button";
import type { ScheduleItem } from "@/hooks/use-schedules";
import type { Locale } from "@/i18n/config";
import { formatCronHuman } from "@/lib/cron-human";

export interface ScheduleListProps {
  readonly schedules: readonly ScheduleItem[];
  readonly isLoading?: boolean;
  readonly onPause: (id: string) => void;
  readonly onResume: (id: string) => void;
  readonly onRunNow: (id: string) => void;
  readonly onDelete: (id: string) => void;
  readonly locale?: Locale;
}

/** Displays recurring schedules with status badges and action buttons. */
export function ScheduleList({
  schedules,
  isLoading = false,
  onPause,
  onResume,
  onRunNow,
  onDelete,
  locale = "th",
}: ScheduleListProps) {
  const isTh = locale === "th";

  if (isLoading) {
    return (
      <div className="space-y-3" aria-busy="true">
        {[1, 2].map((i) => (
          <div
            key={i}
            className="h-20 animate-pulse rounded-lg border border-border bg-surface-elevated"
          />
        ))}
      </div>
    );
  }

  if (schedules.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border bg-surface p-8 text-center">
        <p className="text-sm text-text-muted">
          {isTh ? "ยังไม่มีตารางเวลาอัตโนมัติ" : "No schedules configured yet."}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {schedules.map((item) => {
        const isActive = item.status === "active";
        return (
          <div
            key={item.id}
            data-testid={`schedule-row-${item.id}`}
            className="flex flex-col justify-between gap-3 rounded-lg border border-border bg-surface p-4 sm:flex-row sm:items-center"
          >
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Link
                  href={`/schedules/${item.id}`}
                  className="text-sm font-semibold text-text hover:text-primary hover:underline"
                >
                  {item.name}
                </Link>
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                    isActive
                      ? "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                      : "bg-surface-elevated text-text-muted"
                  }`}
                >
                  {item.status}
                </span>
              </div>
              <p className="text-xs text-text-muted">
                {formatCronHuman(item.cron, locale)} · {item.timezone}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              <Button
                variant="outline"
                size="sm"
                onClick={() => onRunNow(item.id)}
                leftIcon={<Zap className="h-3.5 w-3.5" />}
              >
                {isTh ? "รันทันที" : "Run now"}
              </Button>
              {isActive ? (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onPause(item.id)}
                  leftIcon={<Pause className="h-3.5 w-3.5" />}
                >
                  {isTh ? "หยุดชั่วคราว" : "Pause"}
                </Button>
              ) : (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onResume(item.id)}
                  leftIcon={<Play className="h-3.5 w-3.5" />}
                >
                  {isTh ? "ทำงานต่อ" : "Resume"}
                </Button>
              )}
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onDelete(item.id)}
                leftIcon={<Trash2 className="h-3.5 w-3.5 text-danger" />}
                aria-label={isTh ? `ลบ ${item.name}` : `Delete ${item.name}`}
              >
                {isTh ? "ลบ" : "Delete"}
              </Button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
