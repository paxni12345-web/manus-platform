/**
 * Integrated chat workspace combining mini plan progress, virtualized MessageList, ThinkingIndicator, and Composer.
 *
 * Purpose: Drive the primary left-pane conversation experience with stick-to-bottom auto-scroll and replay read-only handling.
 * Constraints: Zero `any`, self-contained mini plan (no B32 circular/ahead-of-batch import), < 200 LOC.
 */

"use client";

import type { FileRef, Plan, TaskMode, TaskStatus, TodoStatus } from "@agent/contracts";
import { clsx } from "clsx";
import { AlertCircle, CheckCircle2, ChevronDown, ChevronUp, Circle, Loader2, OctagonAlert } from "lucide-react";
import { useState, type ReactNode } from "react";

import { Composer, type ComposerSubmitPayload } from "@/components/chat/Composer";
import { MessageList } from "@/components/chat/MessageList";
import { ThinkingIndicator } from "@/components/chat/ThinkingIndicator";
import type { Locale } from "@/i18n/config";
import type { TimelineMessage, ToolCallEntry } from "@/lib/event-reducer";
import { isFeatureEnabled } from "@/lib/feature-flags";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface ChatPanelProps {
  readonly taskId?: string | null;
  readonly messages?: readonly TimelineMessage[];
  readonly toolCalls?: readonly ToolCallEntry[];
  readonly deliverables?: readonly FileRef[];
  readonly plan?: Plan;
  readonly planSlot?: ReactNode;
  readonly researchSlot?: ReactNode;
  readonly citationsSlot?: ReactNode;
  readonly feedbackSlot?: ReactNode;
  readonly taskStatus?: TaskStatus;
  readonly onSend?: (payload: ComposerSubmitPayload) => Promise<void> | void;
  readonly onDownloadFile?: (file: FileRef) => Promise<void> | void;
  readonly onSelectToolCall?: (call: ToolCallEntry) => void;
  readonly showModeSelector?: boolean;
  readonly mode?: TaskMode;
  readonly onModeChange?: (mode: TaskMode) => void;
  readonly disabled?: boolean;
  readonly locale?: Locale;
  readonly className?: string;
}

function TodoStatusIcon({ status }: { readonly status: TodoStatus }) {
  if (status === "done") return <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-success" aria-hidden="true" />;
  if (status === "in_progress") return <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-primary" aria-hidden="true" />;
  if (status === "blocked") return <OctagonAlert className="h-3.5 w-3.5 shrink-0 text-danger" aria-hidden="true" />;
  return <Circle className="h-3.5 w-3.5 shrink-0 text-text-muted" aria-hidden="true" />;
}

/** Primary chat panel combining mini plan progress, virtualized messages, thinking state, and composer. */
export function ChatPanel({
  taskId: taskIdProp,
  messages: messagesProp,
  toolCalls: toolCallsProp,
  deliverables: deliverablesProp,
  plan: planProp,
  planSlot,
  researchSlot,
  citationsSlot,
  feedbackSlot,
  taskStatus: taskStatusProp,
  onSend,
  onDownloadFile,
  onSelectToolCall,
  showModeSelector = false,
  mode,
  onModeChange,
  disabled: disabledProp,
  locale: localeProp,
  className,
}: ChatPanelProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const activeTask = useTaskStore((s) => s.activeTask);
  const execution = useTaskStore((s) => s.execution);
  const replayMode = useTaskStore((s) => s.replayMode);
  const streamError = useTaskStore((s) => s.streamError);

  const [planExpanded, setPlanExpanded] = useState(false);

  const locale = localeProp ?? storeLocale;
  const resolvedTaskId = taskIdProp !== undefined ? taskIdProp : (activeTask?.id ?? execution.taskId);
  const resolvedStatus = taskStatusProp ?? execution.status;
  const resolvedPlan = planProp ?? execution.plan;
  const resolvedMessages = messagesProp ?? execution.messages;
  const resolvedToolCalls =
    toolCallsProp ?? (messagesProp === undefined ? execution.toolCalls : []);
  const resolvedDeliverables =
    deliverablesProp ?? (messagesProp === undefined ? execution.deliverables : []);

  const doneCount = resolvedPlan.items.filter((item) => item.status === "done").length;
  const totalCount = resolvedPlan.items.length;
  const currentStep =
    resolvedPlan.items.find((item) => item.status === "in_progress") ??
    resolvedPlan.items.find((item) => item.status === "pending");

  const composerDisabled = disabledProp ?? replayMode === "replay";

  return (
    <section
      aria-label={t("chat.title", locale)}
      className={clsx("flex h-full min-h-0 flex-col bg-bg", className)}
    >
      {planSlot ?? (totalCount > 0 && (
        <div className="shrink-0 border-b border-border bg-surface px-3 py-2 sm:px-4">
          <button
            type="button"
            aria-expanded={planExpanded}
            onClick={() => setPlanExpanded((prev) => !prev)}
            className="flex w-full items-center justify-between gap-2 text-left text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-md"
          >
            <div className="flex min-w-0 items-center gap-2">
              <span className="shrink-0 font-semibold text-text">{t("plan.title", locale)}</span>
              <span className="shrink-0 rounded-full bg-surface-elevated px-2 py-0.5 font-mono text-[11px] text-text-muted">
                {t("plan.progress", locale, { done: doneCount, total: totalCount })}
              </span>
              {currentStep && !planExpanded && (
                <span className="truncate text-text-muted">{currentStep.text}</span>
              )}
            </div>
            {planExpanded ? (
              <ChevronUp className="h-4 w-4 shrink-0 text-text-muted" aria-hidden="true" />
            ) : (
              <ChevronDown className="h-4 w-4 shrink-0 text-text-muted" aria-hidden="true" />
            )}
          </button>

          {planExpanded && (
            <ul className="mt-2 space-y-1 border-t border-border/70 pt-2">
              {resolvedPlan.items.map((item) => (
                <li key={item.id} className="flex items-center gap-2 text-xs">
                  <TodoStatusIcon status={item.status} />
                  <span
                    className={clsx(
                      "min-w-0 flex-1 truncate",
                      item.status === "done" ? "text-text-muted line-through" : "text-text",
                    )}
                  >
                    {item.text}
                  </span>
                  <span className="shrink-0 text-[11px] text-text-muted">
                    {t(`plan.status.${item.status}`, locale)}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}

      {streamError && (
        <div
          role="status"
          className="flex items-center gap-2 border-b border-warning/30 bg-warning/10 px-4 py-1.5 text-xs text-warning"
        >
          <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="truncate">{streamError}</span>
        </div>
      )}

      <MessageList
        messages={resolvedMessages}
        toolCalls={resolvedToolCalls}
        deliverables={resolvedDeliverables}
        onDownloadFile={onDownloadFile}
        onSelectToolCall={onSelectToolCall}
        locale={locale}
      />

      {isFeatureEnabled("wide_research") && researchSlot}
      {isFeatureEnabled("citations") && citationsSlot}
      {isFeatureEnabled("analytics") && feedbackSlot}

      <div className="shrink-0 space-y-2 border-t border-border bg-surface/80 px-3 py-2.5 sm:px-4">
        <ThinkingIndicator status={taskStatusProp} locale={locale} />
        <Composer
          taskId={resolvedTaskId}
          taskStatus={resolvedStatus}
          onSend={onSend}
          showModeSelector={showModeSelector}
          mode={mode}
          onModeChange={onModeChange}
          disabled={composerDisabled}
          locale={locale}
        />
      </div>
    </section>
  );
}
