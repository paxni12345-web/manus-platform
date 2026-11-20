/**
 * File attachment picker with drag-and-drop, client-side validation, upload progress, and retry controls.
 *
 * Purpose: Let users attach up to 10 validated files (<= 50 MiB each) before/during task execution.
 * Constraints: Zero `any`, accessible progressbar/alerts, shared validation via use-uploads, < 230 LOC.
 */

"use client";

import { clsx } from "clsx";
import { AlertCircle, CheckCircle2, Paperclip, RefreshCw, Trash2, UploadCloud, X } from "lucide-react";
import { useId, useRef, useState, type ChangeEvent, type DragEvent } from "react";

import {
  MAX_ATTACHMENTS_PER_TASK,
  MAX_UPLOAD_FILE_BYTES,
  UPLOAD_ACCEPT_ATTR,
  useUploads,
  validateUploadFiles,
  type UploadItem,
} from "@/hooks/use-uploads";
import type { Locale } from "@/i18n/config";
import { getFileIconInfo } from "@/lib/file-icons";
import { formatBytes } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface AttachmentPickerProps {
  readonly items?: readonly UploadItem[];
  readonly errors?: readonly string[];
  readonly onFilesSelected?: (files: FileList | readonly File[]) => void | Promise<void>;
  readonly onRemove?: (localId: string) => void;
  readonly onRetry?: (localId: string) => void | Promise<void>;
  readonly onDismissErrors?: () => void;
  readonly maxFileBytes?: number;
  readonly maxFiles?: number;
  readonly variant?: "dropzone" | "compact";
  readonly disabled?: boolean;
  readonly locale?: Locale;
  readonly className?: string;
}

function AttachmentChip({
  item, locale, onRetry, onRemove,
}: {
  readonly item: UploadItem;
  readonly locale: Locale;
  readonly onRetry: (id: string) => void;
  readonly onRemove: (id: string) => void;
}) {
  const info = getFileIconInfo(item.filename, item.mime);
  const Icon = info.icon;
  return (
    <li
      className={clsx(
        "flex min-w-[11rem] max-w-xs items-center gap-2 rounded-md border px-2.5 py-1.5 text-xs",
        item.status === "error" ? "border-danger/50 bg-danger/5 text-danger" : "border-border bg-surface text-text",
      )}
    >
      <Icon className={clsx("h-4 w-4 shrink-0", info.colorClass)} aria-hidden="true" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-1.5">
          <span className="truncate font-medium">{item.filename}</span>
          <span className="shrink-0 text-[11px] text-text-muted">{formatBytes(item.size, locale)}</span>
        </div>
        {(item.status === "queued" || item.status === "uploading") && (
          <div
            role="progressbar"
            aria-label={item.filename}
            aria-valuenow={item.progress}
            aria-valuemin={0}
            aria-valuemax={100}
            className="mt-1 h-1 w-full overflow-hidden rounded-full bg-surface-elevated"
          >
            <div className="h-full bg-primary transition-all" style={{ width: `${item.progress}%` }} />
          </div>
        )}
        {item.status === "error" && item.error && <p className="mt-0.5 truncate text-[11px] text-danger">{item.error}</p>}
      </div>
      {item.status === "completed" && <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-success" aria-hidden="true" />}
      {item.status === "error" && (
        <button type="button" aria-label={`${t("common.retry", locale)} ${item.filename}`} onClick={() => onRetry(item.localId)} className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded hover:bg-surface-elevated">
          <RefreshCw className="h-3 w-3" aria-hidden="true" />
        </button>
      )}
      <button type="button" aria-label={`${t("common.delete", locale)} ${item.filename}`} onClick={() => onRemove(item.localId)} className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded text-text-muted hover:bg-surface-elevated hover:text-text">
        <Trash2 className="h-3 w-3" aria-hidden="true" />
      </button>
    </li>
  );
}

/** Accessible attachment selector, drag-drop zone, validation alert, and upload progress list. */
export function AttachmentPicker({
  items: itemsProp, errors: errorsProp, onFilesSelected, onRemove, onRetry, onDismissErrors,
  maxFileBytes = MAX_UPLOAD_FILE_BYTES, maxFiles = MAX_ATTACHMENTS_PER_TASK,
  variant = "dropzone", disabled = false, locale: localeProp, className,
}: AttachmentPickerProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = localeProp ?? storeLocale;
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [localErrors, setLocalErrors] = useState<readonly string[]>([]);

  const internal = useUploads({ maxFileBytes, maxFiles, locale });
  const isControlled = onFilesSelected !== undefined || itemsProp !== undefined;
  const items = itemsProp ?? (isControlled ? [] : internal.items);
  const activeErrors = localErrors.length > 0 ? localErrors : (errorsProp ?? internal.errors);

  const handleFiles = async (fileList: FileList | readonly File[]): Promise<void> => {
    if (disabled) return;
    if (onFilesSelected) {
      const result = validateUploadFiles(fileList, { existingCount: items.length, maxFileBytes, maxFiles, locale });
      setLocalErrors(result.errors);
      if (result.accepted.length > 0) await onFilesSelected(result.accepted);
      return;
    }
    setLocalErrors([]);
    await internal.addFiles(fileList);
  };

  const handleInputChange = (event: ChangeEvent<HTMLInputElement>): void => {
    if (event.target.files && event.target.files.length > 0) void handleFiles(event.target.files);
    event.target.value = "";
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>): void => { event.preventDefault(); if (!disabled) setIsDragging(true); };
  const handleDragLeave = (event: DragEvent<HTMLDivElement>): void => { if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setIsDragging(false); };
  const handleDrop = (event: DragEvent<HTMLDivElement>): void => {
    event.preventDefault();
    setIsDragging(false);
    if (!disabled && event.dataTransfer.files.length > 0) void handleFiles(event.dataTransfer.files);
  };

  const clearErrors = (): void => { setLocalErrors([]); onDismissErrors?.(); if (!isControlled) internal.dismissErrors(); };

  return (
    <div className={clsx("flex flex-col gap-2", className)}>
      <input ref={inputRef} id={inputId} type="file" multiple accept={UPLOAD_ACCEPT_ATTR} disabled={disabled} aria-label={t("chat.composer.attach", locale)} onChange={handleInputChange} className="sr-only" />

      {variant === "dropzone" ? (
        <div
          onDragEnter={handleDragOver}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          data-dragging={isDragging ? "true" : "false"}
          className={clsx(
            "flex items-center justify-between gap-3 rounded-lg border border-dashed px-3 py-2.5 text-xs transition-colors",
            isDragging ? "border-primary bg-primary/10 text-text" : "border-border bg-surface-elevated/50 text-text-muted",
            disabled && "opacity-50",
          )}
        >
          <div className="flex min-w-0 items-center gap-2">
            <UploadCloud className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
            <span className="truncate">{t("chat.composer.attach", locale)} ({formatBytes(maxFileBytes, locale)} max)</span>
          </div>
          <button type="button" disabled={disabled} onClick={() => inputRef.current?.click()} className="inline-flex h-7 shrink-0 items-center gap-1.5 rounded-md border border-border bg-surface px-2.5 text-xs font-medium text-text hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:pointer-events-none">
            <Paperclip className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{t("chat.composer.attach", locale)}</span>
          </button>
        </div>
      ) : (
        <button type="button" disabled={disabled} aria-label={t("chat.composer.attach", locale)} title={t("chat.composer.attach", locale)} onClick={() => inputRef.current?.click()} className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-border bg-surface text-text-muted transition-colors hover:bg-surface-elevated hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:pointer-events-none disabled:opacity-50">
          <Paperclip className="h-4 w-4" aria-hidden="true" />
        </button>
      )}

      {activeErrors.length > 0 && (
        <div role="alert" className="flex items-start justify-between gap-2 rounded-md border border-danger/40 bg-danger/10 px-3 py-2 text-xs text-danger">
          <div className="flex min-w-0 items-start gap-2">
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <ul className="space-y-0.5">{activeErrors.map((err, i) => <li key={`${i}-${err}`}>{err}</li>)}</ul>
          </div>
          <button type="button" aria-label={t("common.close", locale)} onClick={clearErrors} className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded hover:bg-danger/15">
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      )}

      {items.length > 0 && (
        <ul className="flex flex-wrap gap-2" aria-label={t("chat.composer.attach", locale)}>
          {items.map((item) => (
            <AttachmentChip
              key={item.localId}
              item={item}
              locale={locale}
              onRetry={(id) => void (onRetry ?? internal.retryUpload)(id)}
              onRemove={(id) => (onRemove ?? internal.removeUpload)(id)}
            />
          ))}
        </ul>
      )}
    </div>
  );
}
