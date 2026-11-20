/**
 * Accessible task execution status badge combining semantic color, icon, and localized text.
 *
 * Purpose: Display TaskStatus without relying on color alone (WCAG 1.4.1) from props or task-store.
 * Constraints: Zero `any`, Thai/English i18n via @/lib/i18n, < 120 LOC.
 */

"use client";

import type { TaskStatus } from "@agent/contracts";
import { clsx } from "clsx";
import { Ban, CheckCircle2, Clock, Loader2, PauseCircle, XCircle } from "lucide-react";
import { twMerge } from "tailwind-merge";

import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export type TaskStatusBadgeSize = "sm" | "md";

export interface TaskStatusBadgeProps {
  readonly status?: TaskStatus;
  readonly locale?: Locale;
  readonly size?: TaskStatusBadgeSize;
  readonly showIcon?: boolean;
  readonly className?: string;
}

interface StatusVisualConfig {
  readonly icon: typeof Clock;
  readonly badgeClass: string;
  readonly iconClass?: string;
}

const STATUS_CONFIG: Readonly<Record<TaskStatus, StatusVisualConfig>> = {
  queued: {
    icon: Clock,
    badgeClass: "border-info/40 bg-info/10 text-info",
  },
  running: {
    icon: Loader2,
    badgeClass: "border-primary/40 bg-primary/10 text-primary",
    iconClass: "motion-safe:animate-spin",
  },
  waiting_user: {
    icon: PauseCircle,
    badgeClass: "border-warning/40 bg-warning/10 text-warning",
  },
  done: {
    icon: CheckCircle2,
    badgeClass: "border-success/40 bg-success/10 text-success",
  },
  failed: {
    icon: XCircle,
    badgeClass: "border-danger/40 bg-danger/10 text-danger",
  },
  cancelled: {
    icon: Ban,
    badgeClass: "border-border bg-surface-elevated text-text-muted",
  },
};

const SIZE_CLASSES: Readonly<Record<TaskStatusBadgeSize, { badge: string; icon: string }>> = {
  sm: { badge: "px-2 py-0.5 text-[11px] gap-1", icon: "h-3 w-3" },
  md: { badge: "px-2.5 py-1 text-xs gap-1.5", icon: "h-3.5 w-3.5" },
};

/** Status badge displaying semantic icon + color + localized label for any TaskStatus. */
export function TaskStatusBadge({
  status: statusProp,
  locale: localeProp,
  size = "md",
  showIcon = true,
  className,
}: TaskStatusBadgeProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const storeStatus = useTaskStore((state) => state.execution.status);

  const locale = localeProp ?? storeLocale;
  const resolvedStatus = statusProp ?? storeStatus;
  const config = STATUS_CONFIG[resolvedStatus];
  const Icon = config.icon;
  const sizeSpec = SIZE_CLASSES[size];
  const label = t(`task.status.${resolvedStatus}`, locale);

  return (
    <span
      role="status"
      aria-label={label}
      data-status={resolvedStatus}
      className={twMerge(
        clsx(
          "inline-flex shrink-0 items-center rounded-full border font-medium leading-none whitespace-nowrap",
          config.badgeClass,
          sizeSpec.badge,
          className,
        ),
      )}
    >
      {showIcon && (
        <Icon
          aria-hidden="true"
          data-testid={`status-icon-${resolvedStatus}`}
          className={clsx("shrink-0", sizeSpec.icon, config.iconClass)}
        />
      )}
      <span>{label}</span>
    </span>
  );
}
