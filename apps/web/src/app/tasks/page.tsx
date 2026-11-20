/**
 * Tasks history page supporting search, status filtering, cursor pagination, and new task modal.
 *
 * Purpose: Provide full task history management backed by useTasks, TaskList, and NewTaskDialog.
 * Constraints: Zero `any`, accessible controls, Thai/English i18n, < 100 LOC.
 */

"use client";

import type { TaskStatus } from "@agent/contracts";
import { Plus, RotateCcw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { NewTaskDialog } from "@/components/tasks/NewTaskDialog";
import { TaskList } from "@/components/tasks/TaskList";
import { Button } from "@/components/ui/Button";
import { useTasks } from "@/hooks/use-tasks";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

/** Paginated task history view with search, status filtering, and NewTaskDialog creation. */
export default function TasksPage() {
  const router = useRouter();
  const locale = useUiStore((s) => s.locale);

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<TaskStatus | "all">("all");
  const [dialogOpen, setDialogOpen] = useState(false);
  const [prefillPrompt, setPrefillPrompt] = useState("");

  const {
    tasks,
    isLoading,
    isFetchingNextPage,
    isError,
    error,
    hasNextPage,
    fetchNextPage,
    refetch,
  } = useTasks({ statusFilter, search, limit: 20 });

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-6 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-text">{t("task.list.title", locale)}</h1>
          <p className="text-xs text-text-muted">{t("task.budget.costGuardNote", locale)}</p>
        </div>

        <Button
          onClick={() => {
            setPrefillPrompt("");
            setDialogOpen(true);
          }}
          leftIcon={<Plus className="h-4 w-4" aria-hidden="true" />}
        >
          {t("task.actions.newTask", locale)}
        </Button>
      </header>

      {isError ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-danger/40 bg-danger/10 p-4 text-sm text-danger"
        >
          <span>{error?.message || t("task.errors.loadFailed", locale)}</span>
          <Button
            variant="outline"
            size="sm"
            onClick={() => void refetch()}
            leftIcon={<RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />}
          >
            {t("common.retry", locale)}
          </Button>
        </div>
      ) : (
        <TaskList
          tasks={tasks}
          isLoading={isLoading}
          isFetchingNextPage={isFetchingNextPage}
          hasNextPage={hasNextPage}
          onLoadMore={() => void fetchNextPage()}
          search={search}
          onSearchChange={setSearch}
          statusFilter={statusFilter}
          onStatusFilterChange={setStatusFilter}
          onSelectExample={(prompt) => {
            setPrefillPrompt(prompt);
            setDialogOpen(true);
          }}
          locale={locale}
        />
      )}

      <NewTaskDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        initialPrompt={prefillPrompt}
        onCreated={(created) => router.push(`/tasks/${created.id}`)}
        locale={locale}
      />
    </div>
  );
}
