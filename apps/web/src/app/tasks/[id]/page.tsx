/**
 * Main Manus two-pane Task Execution Workspace uniting Chat+Plan, ComputerPanel, SSE stream, and Replay.
 *
 * Purpose: Render desktop split panes and mobile tab switching (`useMobilePane`) for live and replayed tasks.
 * Constraints: Zero `any`, avoids duplicate SSE connections via streamEnabled=false + useTaskStream, < 200 LOC.
 */

"use client";

import { TERMINAL_TASK_STATUSES, type FileRef } from "@agent/contracts";
import { RotateCcw } from "lucide-react";
import { useParams } from "next/navigation";
import { useState } from "react";

import { ApprovalCard } from "@/components/chat/ApprovalCard";
import { AskUserCard } from "@/components/chat/AskUserCard";
import { BudgetMeter } from "@/components/chat/BudgetMeter";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { TaskStatusBadge } from "@/components/chat/TaskStatusBadge";
import { ComputerPanel } from "@/components/computer/ComputerPanel";
import { TakeoverBanner } from "@/components/computer/TakeoverBanner";
import { TimelineScrubber } from "@/components/computer/TimelineScrubber";
import { FileViewer } from "@/components/files/FileViewer";
import { useMobilePane } from "@/components/layout/AppShell";
import { PlanPanel } from "@/components/plan/PlanPanel";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { useTask } from "@/hooks/use-task";
import { useTaskStream } from "@/hooks/use-task-stream";
import { apiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import TaskWorkspaceLoading from "./loading";

/** Dynamic two-pane task execution and replay workspace (`/tasks/[id]`). */
export default function TaskWorkspacePage() {
  const params = useParams<{ id: string }>();
  const taskId = typeof params?.id === "string" ? params.id : "";
  const locale = useUiStore((s) => s.locale);
  const { mobilePane } = useMobilePane();
  const [selectedFile, setSelectedFile] = useState<FileRef | null>(null);

  const {
    task,
    execution,
    replayMode,
    isLoading,
    isError,
    error,
    refetch,
    postMessage,
  } = useTask(taskId, { streamEnabled: false });

  const activeTaskReady = useTaskStore((s) => s.activeTask?.id === taskId);
  const isTerminal = TERMINAL_TASK_STATUSES.includes(execution.status);
  useTaskStream(taskId, {
    enabled: Boolean(taskId) && activeTaskReady && !isTerminal && replayMode === "live",
  });

  if (isLoading && !task) {
    return <TaskWorkspaceLoading />;
  }

  if (isError && !task) {
    return (
      <div
        role="alert"
        className="mx-auto flex max-w-md flex-col items-center gap-4 px-6 py-16 text-center"
      >
        <p className="text-sm font-medium text-danger">
          {error?.message || t("task.errors.loadFailed", locale)}
        </p>
        <Button
          variant="outline"
          onClick={() => void refetch()}
          leftIcon={<RotateCcw className="h-4 w-4" aria-hidden="true" />}
        >
          {t("common.retry", locale)}
        </Button>
      </div>
    );
  }

  const sendMessage = async ({ content, attachmentIds }: { readonly content: string; readonly attachmentIds: readonly string[] }) => {
    await postMessage({ content, attachments: [...attachmentIds] });
  };

  const budgetNode = (
    <BudgetMeter
      spentUsd={task?.spent_usd}
      maxUsd={task?.budget.max_usd}
      stepsUsed={execution.toolCalls.length}
      maxSteps={task?.budget.max_steps}
      budgetWarning={execution.budgetWarning}
      compact
      locale={locale}
    />
  );

  const leftChatPane = (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <ChatPanel
        taskId={taskId}
        taskStatus={execution.status}
        planSlot={<PlanPanel compact collapsible defaultExpanded locale={locale} />}
        onSend={sendMessage}
        disabled={replayMode === "replay"}
        locale={locale}
        className="min-h-0 flex-1"
      />
      <AskUserCard taskId={taskId} locale={locale} />
      <ApprovalCard taskId={taskId} locale={locale} />
    </div>
  );

  const rightComputerPane = (
    <ComputerPanel
      taskStatus={execution.status}
      locale={locale}
      onSelectFile={setSelectedFile}
      className="h-full min-h-0"
    />
  );

  return (
    <div className="flex h-full min-h-0 flex-col gap-3 p-3 sm:p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface px-3 py-2">
        <div className="flex min-w-0 items-center gap-2.5">
          <TaskStatusBadge status={execution.status} size="sm" locale={locale} />
          <span className="truncate text-xs font-medium text-text-muted">
            {task?.mode ? t(`task.mode.${task.mode}`, locale) : ""}
          </span>
        </div>
        <div className="w-full sm:w-auto sm:min-w-[260px]">{budgetNode}</div>
      </div>

      <TakeoverBanner taskId={taskId} locale={locale} />
      <TimelineScrubber taskId={taskId} locale={locale} />

      <div className="hidden min-h-0 flex-1 gap-4 lg:grid lg:grid-cols-12">
        <div className="flex min-h-0 flex-col lg:col-span-5">{leftChatPane}</div>
        <div className="min-h-0 lg:col-span-7">{rightComputerPane}</div>
      </div>

      <div className="flex min-h-0 flex-1 flex-col lg:hidden">
        {mobilePane === "chat" && leftChatPane}
        {mobilePane === "computer" && rightComputerPane}
        {mobilePane === "plan" && (
          <div className="space-y-3 overflow-y-auto">
            {budgetNode}
            <PlanPanel locale={locale} />
          </div>
        )}
      </div>

      <Dialog
        open={selectedFile !== null}
        onOpenChange={(open) => { if (!open) setSelectedFile(null); }}
        title={selectedFile?.path ?? t("computer.tabs.files", locale)}
        closeLabel={t("common.close", locale)}
        className="max-w-3xl"
      >
        <FileViewer
          file={selectedFile}
          fetchSignedUrl={apiClient.getFileSignedUrl}
          locale={locale}
        />
      </Dialog>
    </div>
  );
}
