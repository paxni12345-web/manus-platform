/**
 * Modal dialog for creating a new autonomous task with prompt validation, mode, attachments, and budget.
 *
 * Purpose: Validate non-empty prompts and Cost Guard limits before dispatching `POST /v1/tasks`.
 * Constraints: Zero `any`, uses accessible Dialog + ModeSelector + AttachmentPicker, < 210 LOC.
 */

"use client";

import {
  DEFAULT_TASK_BUDGET,
  type CreateTaskRequest,
  type TaskMode,
  type TaskResponse,
} from "@agent/contracts";
import { useEffect, useState, type FormEvent } from "react";

import { AttachmentPicker } from "@/components/chat/AttachmentPicker";
import { ModeSelector } from "@/components/chat/ModeSelector";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { useUploads } from "@/hooks/use-uploads";
import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface NewTaskDialogProps {
  readonly open: boolean;
  readonly onClose: () => void;
  readonly initialPrompt?: string;
  readonly initialMode?: TaskMode;
  readonly onCreated?: (task: TaskResponse) => void;
  readonly onCreateTask?: (body: CreateTaskRequest) => Promise<TaskResponse>;
  readonly locale?: Locale;
}

/** Accessible task creation dialog supporting prompt validation, mode, uploads, and Cost Guard budget. */
export function NewTaskDialog({
  open,
  onClose,
  initialPrompt = "",
  initialMode = "fast",
  onCreated,
  onCreateTask,
  locale: localeProp,
}: NewTaskDialogProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = localeProp ?? storeLocale;

  const [prompt, setPrompt] = useState(initialPrompt);
  const [mode, setMode] = useState<TaskMode>(initialMode);
  const [maxUsd, setMaxUsd] = useState<string>(DEFAULT_TASK_BUDGET.max_usd);
  const [maxSteps, setMaxSteps] = useState<string>(String(DEFAULT_TASK_BUDGET.max_steps));
  const [maxSeconds, setMaxSeconds] = useState<string>(String(DEFAULT_TASK_BUDGET.max_seconds));
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const uploads = useUploads({ locale });

  useEffect(() => {
    if (!open) return;
    setPrompt(initialPrompt);
    setMode(initialMode);
    setError(null);
  }, [open, initialPrompt, initialMode]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = prompt.trim();
    if (!trimmed) {
      setError(
        locale === "th" ? "กรุณาระบุรายละเอียดงานก่อนเริ่มต้น" : "Please enter a task prompt",
      );
      return;
    }

    const parsedUsd = Number.parseFloat(maxUsd);
    const parsedSteps = Number.parseInt(maxSteps, 10);
    const parsedSeconds = Number.parseInt(maxSeconds, 10);
    if (
      !Number.isFinite(parsedUsd) || parsedUsd <= 0 ||
      !Number.isFinite(parsedSteps) || parsedSteps < 1 ||
      !Number.isFinite(parsedSeconds) || parsedSeconds < 30
    ) {
      setError(t("errors.VALIDATION_ERROR", locale));
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      const dispatch = onCreateTask ?? apiClient.createTask;
      const created = await dispatch({
        prompt: trimmed,
        mode,
        attachments: [...uploads.uploadedFileIds],
        budget: {
          max_usd: parsedUsd.toFixed(2),
          max_steps: parsedSteps,
          max_seconds: parsedSeconds,
        },
      });
      uploads.clearUploads();
      setPrompt("");
      onCreated?.(created);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("common.unknownError", locale));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => { if (!next) onClose(); }}
      title={t("task.actions.newTask", locale)}
      description={t("task.budget.costGuardNote", locale)}
      closeLabel={t("common.close", locale)}
      className="max-w-xl"
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        <div>
          <label htmlFor="new-task-prompt" className="mb-1.5 block text-xs font-medium text-text">
            Prompt
          </label>
          <textarea
            id="new-task-prompt"
            rows={4}
            value={prompt}
            onChange={(e) => {
              setPrompt(e.target.value);
              if (error) setError(null);
            }}
            placeholder={t("home.promptPlaceholder", locale)}
            className="w-full rounded-md border border-border bg-bg px-3 py-2 text-sm text-text placeholder:text-text-muted focus:outline-none focus:ring-2 focus:ring-accent"
          />
        </div>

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

        <div className="grid grid-cols-3 gap-2">
          <label className="block text-xs text-text-muted">
            <span>Max USD ($)</span>
            <input
              type="number"
              min="0.05"
              step="0.05"
              value={maxUsd}
              onChange={(e) => setMaxUsd(e.target.value)}
              className="mt-1 h-8 w-full rounded border border-border bg-bg px-2 font-mono text-xs text-text"
            />
          </label>
          <label className="block text-xs text-text-muted">
            <span>Max Steps</span>
            <input
              type="number"
              min="1"
              step="1"
              value={maxSteps}
              onChange={(e) => setMaxSteps(e.target.value)}
              className="mt-1 h-8 w-full rounded border border-border bg-bg px-2 font-mono text-xs text-text"
            />
          </label>
          <label className="block text-xs text-text-muted">
            <span>Max Secs</span>
            <input
              type="number"
              min="30"
              step="30"
              value={maxSeconds}
              onChange={(e) => setMaxSeconds(e.target.value)}
              className="mt-1 h-8 w-full rounded border border-border bg-bg px-2 font-mono text-xs text-text"
            />
          </label>
        </div>

        {error && (
          <p role="alert" className="rounded border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={onClose}>
            {t("common.cancel", locale)}
          </Button>
          <Button type="submit" loading={submitting} disabled={uploads.isUploading}>
            {t("home.startTask", locale)}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
