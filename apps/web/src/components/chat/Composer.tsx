/**
 * Auto-expanding chat composer with Thai/CJK IME composition guard, attachments, and interjection send.
 *
 * Purpose: Let users compose prompts, attach validated files, and send follow-ups during active tasks.
 * Constraints: Zero `any`, strict IME guard (isComposing / keyCode === 229), < 230 LOC.
 */

"use client";

import type { FileId, TaskMode, TaskStatus } from "@agent/contracts";
import { clsx } from "clsx";
import { ArrowUp, Loader2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type ChangeEvent, type DragEvent, type FormEvent, type KeyboardEvent } from "react";
import { twMerge } from "tailwind-merge";

import { AttachmentPicker } from "@/components/chat/AttachmentPicker";
import { ModeSelector } from "@/components/chat/ModeSelector";
import { Button } from "@/components/ui/Button";
import { useToast } from "@/components/ui/Toast";
import { useUploads } from "@/hooks/use-uploads";
import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

const MAX_TEXTAREA_HEIGHT_PX = 180;

export interface ComposerSubmitPayload {
  readonly content: string;
  readonly attachmentIds: readonly FileId[];
}

export interface ComposerProps {
  readonly taskId?: string | null;
  readonly taskStatus?: TaskStatus;
  readonly onSend?: (payload: ComposerSubmitPayload) => Promise<void> | void;
  readonly showModeSelector?: boolean;
  readonly mode?: TaskMode;
  readonly onModeChange?: (mode: TaskMode) => void;
  readonly disabled?: boolean;
  readonly placeholder?: string;
  readonly locale?: Locale;
  readonly className?: string;
}

/** Accessible auto-expanding message composer with IME-safe Enter handling and file uploads. */
export function Composer({
  taskId: taskIdProp, taskStatus: taskStatusProp, onSend, showModeSelector = false,
  mode, onModeChange, disabled = false, placeholder: placeholderProp, locale: localeProp, className,
}: ComposerProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const activeTask = useTaskStore((s) => s.activeTask);
  const storeStatus = useTaskStore((s) => s.execution.status);
  const liveTaskId = useTaskStore((s) => s.execution.taskId);
  const { toast } = useToast();

  const locale = localeProp ?? storeLocale;
  const resolvedTaskId = taskIdProp !== undefined ? taskIdProp : (activeTask?.id ?? liveTaskId);
  const resolvedStatus = taskStatusProp ?? storeStatus;
  const isRunning = resolvedStatus === "running" || resolvedStatus === "queued";

  const [value, setValue] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const isComposingRef = useRef(false);
  const uploads = useUploads({ locale });

  const resizeTextarea = useCallback((el: HTMLTextAreaElement | null) => {
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT_PX)}px`;
  }, []);

  useEffect(() => { resizeTextarea(textareaRef.current); }, [value, resizeTextarea]);

  const trimmed = value.trim();
  const canSend = (trimmed.length > 0 || uploads.uploadedFileIds.length > 0) && !disabled && !submitting && !uploads.isUploading;
  const placeholder = placeholderProp ?? (isRunning ? t("chat.composer.placeholderRunning", locale) : t("chat.composer.placeholder", locale));

  const submitMessage = async (): Promise<void> => {
    if (!canSend) return;
    setSubmitting(true);
    try {
      const payload: ComposerSubmitPayload = { content: trimmed, attachmentIds: uploads.uploadedFileIds };
      if (onSend) await onSend(payload);
      else if (resolvedTaskId) await apiClient.postTaskMessage(resolvedTaskId, { content: trimmed || null, attachments: [...uploads.uploadedFileIds] });
      setValue("");
      uploads.clearUploads();
      if (textareaRef.current) textareaRef.current.style.height = "auto";
    } catch (err) {
      toast({ title: err instanceof Error && err.message ? err.message : t("common.unknownError", locale), variant: "error" });
    } finally {
      setSubmitting(false);
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>): void => {
    const isImeComposing = isComposingRef.current || event.nativeEvent.isComposing || event.keyCode === 229;
    if (event.key === "Enter" && !event.shiftKey) {
      if (isImeComposing) return;
      event.preventDefault();
      void submitMessage();
    }
  };

  const handleTextChange = (event: ChangeEvent<HTMLTextAreaElement>): void => {
    setValue(event.target.value);
    resizeTextarea(event.currentTarget);
  };

  const handleDrop = (event: DragEvent<HTMLFormElement>): void => {
    event.preventDefault();
    setDragOver(false);
    if (!disabled && event.dataTransfer.files.length > 0) void uploads.addFiles(event.dataTransfer.files);
  };

  return (
    <form
      onSubmit={(e: FormEvent<HTMLFormElement>) => { e.preventDefault(); void submitMessage(); }}
      onDragEnter={(e) => { e.preventDefault(); if (!disabled) setDragOver(true); }}
      onDragOver={(e) => { e.preventDefault(); if (!disabled) setDragOver(true); }}
      onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDragOver(false); }}
      onDrop={handleDrop}
      className={twMerge(clsx("flex flex-col gap-2 rounded-xl border bg-surface p-3 shadow-panel transition-colors", dragOver ? "border-primary bg-primary/5" : "border-border", className))}
    >
      {showModeSelector && <ModeSelector value={mode} onChange={onModeChange} compact disabled={disabled || submitting} locale={locale} />}

      {(uploads.items.length > 0 || uploads.errors.length > 0) && (
        <AttachmentPicker
          variant="compact"
          items={uploads.items}
          errors={uploads.errors}
          onFilesSelected={uploads.addFiles}
          onRemove={uploads.removeUpload}
          onRetry={uploads.retryUpload}
          onDismissErrors={uploads.dismissErrors}
          disabled={disabled || submitting}
          locale={locale}
        />
      )}

      <textarea
        ref={textareaRef}
        rows={1}
        value={value}
        disabled={disabled || submitting}
        placeholder={placeholder}
        aria-label={placeholder}
        onChange={handleTextChange}
        onKeyDown={handleKeyDown}
        onCompositionStart={() => { isComposingRef.current = true; }}
        onCompositionEnd={() => { isComposingRef.current = false; }}
        className="max-h-[180px] w-full resize-none overflow-y-auto bg-transparent text-sm text-text placeholder:text-text-muted focus:outline-none disabled:opacity-50"
      />

      <div className="flex items-center justify-between gap-2 pt-1">
        <div className="flex min-w-0 items-center gap-2">
          <AttachmentPicker variant="compact" items={[]} errors={[]} onFilesSelected={uploads.addFiles} disabled={disabled || submitting} locale={locale} />
          <span className="hidden truncate text-[11px] text-text-muted sm:inline">{t("chat.composer.shiftEnterHint", locale)}</span>
        </div>

        <Button
          type="submit"
          variant="primary"
          size="sm"
          disabled={!canSend}
          loading={submitting}
          aria-label={submitting ? t("chat.composer.sending", locale) : t("chat.composer.send", locale)}
          rightIcon={uploads.isUploading ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />}
        >
          <span>{submitting ? t("chat.composer.sending", locale) : t("chat.composer.send", locale)}</span>
        </Button>
      </div>
    </form>
  );
}
