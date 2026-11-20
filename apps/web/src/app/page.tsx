/**
 * Home landing page featuring prompt composer, mode selector, starter examples, and recent tasks.
 *
 * Purpose: Let users launch a new autonomous task directly or resume recent tasks from Home.
 * Constraints: Zero `any`, IME-safe Enter handling, Thai/English localization, < 180 LOC.
 */

"use client";

import type { TaskMode } from "@agent/contracts";
import { ArrowUp, ListTodo } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent, type KeyboardEvent } from "react";

import { AttachmentPicker } from "@/components/chat/AttachmentPicker";
import { ModeSelector } from "@/components/chat/ModeSelector";
import { EmptyState } from "@/components/tasks/EmptyState";
import { TaskListItem } from "@/components/tasks/TaskListItem";
import { Button } from "@/components/ui/Button";
import { useTasks } from "@/hooks/use-tasks";
import { useUploads } from "@/hooks/use-uploads";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

/** Home workspace entrypoint with prompt input, execution mode toggle, examples, and recent tasks. */
export default function HomePage() {
  const router = useRouter();
  const locale = useUiStore((s) => s.locale);

  const [prompt, setPrompt] = useState("");
  const [mode, setMode] = useState<TaskMode>("fast");
  const [submitError, setSubmitError] = useState<string | null>(null);

  const uploads = useUploads({ locale });
  const { tasks, isLoading, createTask, isCreating } = useTasks({ limit: 5 });

  const submitPrompt = async () => {
    const trimmed = prompt.trim();
    if (!trimmed) {
      setSubmitError(
        locale === "th" ? "กรุณาระบุรายละเอียดงานก่อนเริ่มต้น" : "Please enter a task prompt",
      );
      return;
    }

    setSubmitError(null);
    try {
      const created = await createTask({
        prompt: trimmed,
        mode,
        attachments: [...uploads.uploadedFileIds],
      });
      uploads.clearUploads();
      router.push(`/tasks/${created.id}`);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : t("common.unknownError", locale));
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void submitPrompt();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.nativeEvent.isComposing || event.keyCode === 229) return;
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submitPrompt();
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-8 px-4 py-8 sm:px-6">
      <header className="space-y-2 text-center">
        <h1 className="text-2xl font-bold tracking-tight text-text sm:text-3xl">
          {t("home.heroTitle", locale)}
        </h1>
        <p className="mx-auto max-w-2xl text-sm text-text-muted">
          {t("home.heroSubtitle", locale)}
        </p>
      </header>

      <form
        onSubmit={handleSubmit}
        className="space-y-4 rounded-xl border border-border bg-surface p-4 shadow-sm sm:p-5"
      >
        <textarea
          rows={4}
          value={prompt}
          onChange={(e) => {
            setPrompt(e.target.value);
            if (submitError) setSubmitError(null);
          }}
          onKeyDown={handleKeyDown}
          placeholder={t("home.promptPlaceholder", locale)}
          aria-label={t("home.startTask", locale)}
          className="w-full resize-y rounded-lg border border-border bg-bg px-3.5 py-2.5 text-sm text-text placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-accent"
        />

        <ModeSelector value={mode} onChange={setMode} compact locale={locale} />

        <AttachmentPicker
          items={uploads.items}
          errors={uploads.errors}
          onFilesSelected={uploads.addFiles}
          onRemove={uploads.removeUpload}
          onRetry={uploads.retryUpload}
          onDismissErrors={uploads.dismissErrors}
          variant="compact"
          locale={locale}
        />

        {submitError && (
          <p role="alert" className="rounded border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
            {submitError}
          </p>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3">
          <p className="text-xs text-text-muted">{t("task.budget.costGuardNote", locale)}</p>
          <Button
            type="submit"
            loading={isCreating}
            disabled={uploads.isUploading}
            rightIcon={<ArrowUp className="h-4 w-4" aria-hidden="true" />}
          >
            {t("home.startTask", locale)}
          </Button>
        </div>
      </form>

      <section aria-labelledby="recent-tasks-heading" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 id="recent-tasks-heading" className="text-sm font-semibold text-text">
            {t("home.recentTasksTitle", locale)}
          </h2>
          <Link
            href="/tasks"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <ListTodo className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t("nav.tasks", locale)}</span>
          </Link>
        </div>

        {!isLoading && tasks.length === 0 ? (
          <EmptyState onSelectExample={(text) => setPrompt(text)} locale={locale} />
        ) : (
          <ul className="space-y-2.5">
            {tasks.map((task) => (
              <TaskListItem key={task.id} task={task} locale={locale} />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
