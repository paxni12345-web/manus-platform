/**
 * Live agent activity indicator displaying thinking, active tool execution, or waiting-for-user status.
 *
 * Purpose: Give users clear, non-color-only visual + screen-reader feedback inside ChatPanel.
 * Constraints: Zero `any`, accessible role="status", Thai/English i18n, < 120 LOC.
 */

"use client";

import type { TaskStatus } from "@agent/contracts";
import { clsx } from "clsx";
import { Clock, Loader2, MessageCircleQuestion, Wrench } from "lucide-react";

import type { Locale } from "@/i18n/config";
import type { ToolCallEntry } from "@/lib/event-reducer";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export type ThinkingStateKind = "queued" | "thinking" | "running_tool" | "waiting_user";

export interface ThinkingIndicatorProps {
  readonly status?: TaskStatus;
  readonly activeTool?: string | null;
  readonly locale?: Locale;
  readonly className?: string;
}

const TERMINAL_STATUSES: ReadonlySet<TaskStatus> = new Set(["done", "failed", "cancelled"]);

function findRunningToolName(toolCalls: readonly ToolCallEntry[]): string | null {
  for (let i = toolCalls.length - 1; i >= 0; i -= 1) {
    const call = toolCalls[i];
    if (call && call.status === "running") {
      return call.tool;
    }
  }
  return null;
}

/** Accessible live activity indicator for queued, thinking, running tool, and waiting-user states. */
export function ThinkingIndicator({
  status: statusProp,
  activeTool: activeToolProp,
  locale: localeProp,
  className,
}: ThinkingIndicatorProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const storeStatus = useTaskStore((s) => s.execution.status);
  const storeToolCalls = useTaskStore((s) => s.execution.toolCalls);
  const hasTask = useTaskStore((s) => Boolean(s.activeTask || s.execution.taskId));

  const locale = localeProp ?? storeLocale;
  const status = statusProp ?? storeStatus;
  const activeTool =
    activeToolProp !== undefined ? activeToolProp : findRunningToolName(storeToolCalls);

  if ((statusProp === undefined && !hasTask) || TERMINAL_STATUSES.has(status)) {
    return null;
  }

  let stateKind: ThinkingStateKind = "thinking";
  let label = t("chat.thinking", locale);
  let toneClass = "border-info/30 bg-info/10 text-info";
  let icon = <Loader2 className="h-3.5 w-3.5 shrink-0 motion-safe:animate-spin" aria-hidden="true" />;

  if (status === "waiting_user") {
    stateKind = "waiting_user";
    label = t("chat.waitingUser", locale);
    toneClass = "border-warning/40 bg-warning/10 text-warning";
    icon = <MessageCircleQuestion className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
  } else if (activeTool) {
    stateKind = "running_tool";
    label = t("chat.runningTool", locale, { tool: activeTool });
    toneClass = "border-primary/30 bg-primary/10 text-primary";
    icon = <Wrench className="h-3.5 w-3.5 shrink-0 motion-safe:animate-pulse" aria-hidden="true" />;
  } else if (status === "queued") {
    stateKind = "queued";
    label = t("task.status.queued", locale);
    toneClass = "border-border bg-surface-elevated text-text-muted";
    icon = <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />;
  }

  return (
    <div
      role="status"
      aria-live="polite"
      data-state={stateKind}
      className={clsx(
        "inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium",
        toneClass,
        className,
      )}
    >
      {icon}
      <span className="truncate">{label}</span>
    </div>
  );
}
