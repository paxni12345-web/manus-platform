/**
 * Single task history row showing title, live status badge, mode, relative time, and cost.
 *
 * Purpose: Render clickable navigation rows linking directly to `/tasks/[id]`.
 * Constraints: Zero `any`, accessible link semantics, < 90 LOC.
 */

"use client";

import type { TaskSummary } from "@agent/contracts";
import { clsx } from "clsx";
import Link from "next/link";

import { TaskStatusBadge } from "@/components/chat/TaskStatusBadge";
import type { Locale } from "@/i18n/config";
import { formatDateTime, formatMoney, formatRelativeTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface TaskListItemProps {
  readonly task: TaskSummary;
  readonly selected?: boolean;
  readonly onSelect?: (task: TaskSummary) => void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Accessible task list link card displaying title, status, execution mode, timestamp, and USD cost. */
export function TaskListItem({
  task,
  selected = false,
  onSelect,
  locale: localeProp,
  className,
}: TaskListItemProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = localeProp ?? storeLocale;

  return (
    <li className={className}>
      <Link
        href={`/tasks/${task.id}`}
        onClick={() => onSelect?.(task)}
        aria-current={selected ? "page" : undefined}
        className={clsx(
          "flex flex-col gap-2 rounded-lg border p-3.5 transition-colors sm:flex-row sm:items-center sm:justify-between",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
          selected
            ? "border-primary/50 bg-surface-elevated"
            : "border-border bg-surface hover:border-primary/40 hover:bg-surface-elevated/60",
        )}
      >
        <div className="min-w-0 flex-1 space-y-1">
          <p className="truncate text-sm font-medium text-text">{task.title}</p>
          <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
            <span className="rounded bg-surface-elevated px-1.5 py-0.5 text-[11px] font-medium text-text">
              {t(`task.mode.${task.mode}`, locale)}
            </span>
            <time dateTime={task.created_at} title={formatDateTime(task.created_at, locale)}>
              {formatRelativeTime(task.created_at, locale)}
            </time>
          </div>
        </div>

        <div className="flex shrink-0 items-center justify-between gap-3 sm:justify-end">
          <span className="font-mono text-xs text-text-muted">
            {formatMoney(task.spent_usd, locale)}
          </span>
          <TaskStatusBadge status={task.status} size="sm" locale={locale} />
        </div>
      </Link>
    </li>
  );
}
