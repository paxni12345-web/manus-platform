/**
 * Paginated task history list with search input, status filter pills, and infinite scroll loading.
 *
 * Purpose: Render user tasks with cursor pagination, loading skeletons, and empty starter examples.
 * Constraints: Zero `any`, IntersectionObserver + button fallback for load more, < 170 LOC.
 */

"use client";

import type { TaskStatus, TaskSummary } from "@agent/contracts";
import { clsx } from "clsx";
import { Search } from "lucide-react";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

import { EmptyState } from "./EmptyState";
import { TaskListItem } from "./TaskListItem";

const STATUS_FILTERS: ReadonlyArray<TaskStatus | "all"> = [
  "all", "running", "waiting_user", "queued", "done", "failed", "cancelled",
];

export interface TaskListProps {
  readonly tasks: readonly TaskSummary[];
  readonly isLoading?: boolean;
  readonly isFetchingNextPage?: boolean;
  readonly hasNextPage?: boolean;
  readonly onLoadMore?: () => void;
  readonly search?: string;
  readonly onSearchChange?: (value: string) => void;
  readonly statusFilter?: TaskStatus | "all";
  readonly onStatusFilterChange?: (status: TaskStatus | "all") => void;
  readonly onSelectTask?: (task: TaskSummary) => void;
  readonly onSelectExample?: (prompt: string) => void;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Task history list combining search/status filtering, infinite scroll sentinel, and load-more button. */
export function TaskList({
  tasks,
  isLoading = false,
  isFetchingNextPage = false,
  hasNextPage = false,
  onLoadMore,
  search = "",
  onSearchChange,
  statusFilter = "all",
  onStatusFilterChange,
  onSelectTask,
  onSelectExample,
  locale: localeProp,
  className,
}: TaskListProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = localeProp ?? storeLocale;
  const sentinelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!hasNextPage || isFetchingNextPage || !onLoadMore || !sentinelRef.current) return;
    if (typeof IntersectionObserver === "undefined") return;

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          onLoadMore();
        }
      },
      { rootMargin: "160px" },
    );
    observer.observe(sentinelRef.current);
    return () => observer.disconnect();
  }, [hasNextPage, isFetchingNextPage, onLoadMore]);

  return (
    <div className={clsx("space-y-4", className)}>
      {(onSearchChange || onStatusFilterChange) && (
        <div className="space-y-3">
          {onSearchChange && (
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" aria-hidden="true" />
              <input
                type="search"
                value={search}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder={t("task.list.searchPlaceholder", locale)}
                aria-label={t("common.search", locale)}
                className="h-9 w-full rounded-md border border-border bg-surface pl-9 pr-3 text-sm text-text placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-accent"
              />
            </div>
          )}

          {onStatusFilterChange && (
            <div role="group" aria-label={t("task.list.filterStatus", locale)} className="flex flex-wrap gap-1.5">
              {STATUS_FILTERS.map((status) => {
                const active = statusFilter === status;
                const label = status === "all" ? t("common.all", locale) : t(`task.status.${status}`, locale);
                return (
                  <button
                    key={status}
                    type="button"
                    aria-pressed={active}
                    onClick={() => onStatusFilterChange(status)}
                    className={clsx(
                      "rounded-full border px-2.5 py-1 text-xs font-medium transition-colors",
                      "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent",
                      active
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border bg-surface text-text-muted hover:bg-surface-elevated hover:text-text",
                    )}
                  >
                    {label}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}

      {isLoading ? (
        <div className="space-y-2.5" aria-busy="true" aria-label={t("common.loading", locale)}>
          <Skeleton variant="rect" height={64} />
          <Skeleton variant="rect" height={64} />
          <Skeleton variant="rect" height={64} />
        </div>
      ) : tasks.length === 0 ? (
        <EmptyState onSelectExample={onSelectExample} locale={locale} />
      ) : (
        <>
          <ul aria-label={t("task.list.title", locale)} className="space-y-2.5">
            {tasks.map((task) => (
              <TaskListItem key={task.id} task={task} onSelect={onSelectTask} locale={locale} />
            ))}
          </ul>

          {hasNextPage && (
            <div className="flex flex-col items-center gap-2 pt-2">
              <div ref={sentinelRef} className="h-1 w-full" aria-hidden="true" />
              <Button
                variant="outline"
                size="sm"
                loading={isFetchingNextPage}
                onClick={onLoadMore}
              >
                {t("task.list.loadMore", locale)}
              </Button>
            </div>
          )}
        </>
      )}
    </div>
  );
}
