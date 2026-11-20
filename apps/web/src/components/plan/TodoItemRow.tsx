/**
 * Accessible single-row representation of a TodoItem in an execution plan.
 *
 * Purpose: Render pending, in_progress, done, and blocked states with icon + color + localized text.
 * Constraints: Zero `any`, WCAG 1.4.1 non-color cues + aria-current="step", < 120 LOC.
 */

"use client";

import type { TodoItem, TodoStatus } from "@agent/contracts";
import { clsx } from "clsx";
import { AlertTriangle, CheckCircle2, Circle, Loader2 } from "lucide-react";
import { twMerge } from "tailwind-merge";

import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface TodoItemRowProps {
  readonly item: TodoItem;
  readonly index?: number;
  readonly locale?: Locale;
  readonly className?: string;
}

interface TodoVisualConfig {
  readonly icon: typeof Circle;
  readonly rowClass: string;
  readonly iconClass: string;
  readonly textClass: string;
  readonly badgeClass: string;
}

const TODO_CONFIG: Readonly<Record<TodoStatus, TodoVisualConfig>> = {
  pending: {
    icon: Circle,
    rowClass: "border-border bg-surface",
    iconClass: "text-text-muted",
    textClass: "text-text",
    badgeClass: "border-border bg-surface-elevated text-text-muted",
  },
  in_progress: {
    icon: Loader2,
    rowClass: "border-primary/40 bg-primary/5",
    iconClass: "text-primary motion-safe:animate-spin",
    textClass: "font-medium text-text",
    badgeClass: "border-primary/30 bg-primary/10 text-primary",
  },
  done: {
    icon: CheckCircle2,
    rowClass: "border-border/70 bg-surface/60",
    iconClass: "text-success",
    textClass: "text-text-muted line-through",
    badgeClass: "border-success/30 bg-success/10 text-success",
  },
  blocked: {
    icon: AlertTriangle,
    rowClass: "border-danger/40 bg-danger/5",
    iconClass: "text-danger",
    textClass: "font-medium text-danger",
    badgeClass: "border-danger/30 bg-danger/10 text-danger",
  },
};

/** Single execution plan todo row showing accessible status icon, step text, and localized badge. */
export function TodoItemRow({
  item,
  index,
  locale: localeProp,
  className,
}: TodoItemRowProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;

  const config = TODO_CONFIG[item.status];
  const Icon = config.icon;
  const statusLabel = t(`plan.status.${item.status}`, locale);
  const prefix = index !== undefined ? `${index + 1}. ` : "";

  return (
    <li
      data-todo-id={item.id}
      data-status={item.status}
      aria-current={item.status === "in_progress" ? "step" : undefined}
      aria-label={`${prefix}${item.text} (${statusLabel})`}
      className={twMerge(
        clsx(
          "flex items-start justify-between gap-2.5 rounded-md border px-3 py-2 transition-colors",
          config.rowClass,
          className,
        ),
      )}
    >
      <div className="flex min-w-0 flex-1 items-start gap-2">
        <Icon
          aria-hidden="true"
          data-testid={`todo-icon-${item.status}`}
          className={clsx("mt-0.5 h-4 w-4 shrink-0", config.iconClass)}
        />
        <span className={clsx("min-w-0 break-words text-sm leading-snug", config.textClass)}>
          {item.text}
        </span>
      </div>
      <span
        className={clsx(
          "shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium leading-none whitespace-nowrap",
          config.badgeClass,
        )}
      >
        {statusLabel}
      </span>
    </li>
  );
}
