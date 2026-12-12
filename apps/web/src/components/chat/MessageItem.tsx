/**
 * Single chat message row rendering sanitized Markdown, code blocks, deliverables, and copy action.
 *
 * Purpose: Display user, assistant, and system messages safely without XSS vulnerabilities.
 * Constraints: Zero `any`, DOMPurify sanitization via @/lib/markdown, < 200 LOC.
 */

"use client";

import type { AttachmentRef, FileRef } from "@agent/contracts";
import { clsx } from "clsx";
import { Bot, Check, Copy, Download, Info, Loader2, Paperclip, User } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import type { TimelineMessage } from "@/lib/event-reducer";
import { getFileIconInfo } from "@/lib/file-icons";
import { formatBytes, formatDateTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { renderMarkdown } from "@/lib/markdown";
import { useUiStore } from "@/stores/ui-store";

export interface MessageItemProps {
  readonly message: TimelineMessage;
  readonly attachments?: readonly AttachmentRef[];
  readonly deliverables?: readonly FileRef[];
  readonly onDownloadFile?: (file: FileRef) => Promise<void> | void;
  readonly locale?: Locale;
  readonly className?: string;
}

function getFileBaseName(filePath: string): string {
  const parts = filePath.split("/");
  return parts[parts.length - 1] || filePath;
}

/** Accessible chat message bubble with DOMPurify-sanitized Markdown, copy button, and deliverable links. */
export function MessageItem({
  message,
  attachments = [],
  deliverables = [],
  onDownloadFile,
  locale: localeProp,
  className,
}: MessageItemProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = localeProp ?? storeLocale;

  const [copied, setCopied] = useState(false);
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  const isUser = message.role === "user";
  const isSystem = message.role === "system";

  // Pre-sanitized through DOMPurify allowlists & URL protocol checks in src/lib/markdown.ts.
  const sanitizedHtml = useMemo(
    () => (isUser ? "" : renderMarkdown(message.content)),
    [isUser, message.content],
  );

  const handleCopy = async (): Promise<void> => {
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(message.content);
    }
    if (copyTimerRef.current !== null) {
      clearTimeout(copyTimerRef.current);
    }
    setCopied(true);
    copyTimerRef.current = setTimeout(() => {
      copyTimerRef.current = null;
      setCopied(false);
    }, 1500);
  };

  const handleDownload = async (file: FileRef): Promise<void> => {
    setDownloadingId(file.id);
    try {
      if (onDownloadFile) {
        await onDownloadFile(file);
        return;
      }
      const signed = await apiClient.getFileSignedUrl(file.id);
      if (typeof window !== "undefined") {
        window.open(signed.url, "_blank", "noopener,noreferrer");
      }
    } finally {
      setDownloadingId(null);
    }
  };

  const timeLabel = formatDateTime(message.ts, locale, { timeStyle: "short" });

  return (
    <article
      aria-label={`${message.role} message`}
      data-role={message.role}
      className={clsx(
        "group flex w-full gap-3 px-1 py-2",
        isUser ? "justify-end" : "justify-start",
        className,
      )}
    >
      {!isUser && (
        <div
          aria-hidden="true"
          className={clsx(
            "mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border",
            isSystem
              ? "border-border bg-surface-elevated text-text-muted"
              : "border-primary/30 bg-primary/10 text-primary",
          )}
        >
          {isSystem ? <Info className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}
        </div>
      )}

      <div
        className={clsx(
          "min-w-0 max-w-[85%] rounded-xl border px-3.5 py-2.5 text-sm shadow-sm sm:max-w-[78%]",
          isUser
            ? "border-primary/20 bg-primary/10 text-text"
            : isSystem
              ? "border-border bg-surface-elevated text-text-muted"
              : "border-border bg-surface text-text",
        )}
      >
        <div className="mb-1 flex items-center justify-between gap-3 text-[11px] text-text-muted">
          <time dateTime={message.ts}>{timeLabel}</time>
          <button
            type="button"
            onClick={() => void handleCopy()}
            aria-label={copied ? t("common.copied", locale) : t("common.copy", locale)}
            className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] text-text-muted transition-colors hover:bg-surface-elevated hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            {copied ? (
              <Check className="h-3 w-3 text-success" aria-hidden="true" />
            ) : (
              <Copy className="h-3 w-3" aria-hidden="true" />
            )}
            <span>{copied ? t("common.copied", locale) : t("common.copy", locale)}</span>
          </button>
        </div>

        {isUser ? (
          <p className="whitespace-pre-wrap break-words leading-relaxed">{message.content}</p>
        ) : (
          <div
            className="prose-agent text-sm leading-relaxed [&>*:first-child]:mt-0 [&>*:last-child]:mb-0"
            dangerouslySetInnerHTML={{ __html: sanitizedHtml }}
          />
        )}

        {message.streaming && (
          <span
            aria-label={t("chat.thinking", locale)}
            className="mt-1 inline-block h-3.5 w-1.5 animate-pulse rounded-sm bg-primary align-middle"
          />
        )}

        {attachments.length > 0 && (
          <ul className="mt-2 flex flex-wrap gap-1.5 border-t border-border/60 pt-2">
            {attachments.map((att) => (
              <li
                key={att.file_id}
                className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface-elevated px-2 py-1 text-xs text-text-muted"
              >
                <Paperclip className="h-3 w-3 shrink-0" aria-hidden="true" />
                <span className="max-w-[12rem] truncate text-text">{att.name}</span>
                <span>({formatBytes(att.size, locale)})</span>
              </li>
            ))}
          </ul>
        )}

        {deliverables.length > 0 && (
          <div className="mt-2.5 space-y-1.5 border-t border-border pt-2">
            <p className="text-xs font-semibold text-text">
              {t("chat.deliverables.title", locale)}
            </p>
            <div className="flex flex-wrap gap-2">
              {deliverables.map((file) => {
                const info = getFileIconInfo(file.path, file.mime);
                const FileIcon = info.icon;
                const busy = downloadingId === file.id;
                return (
                  <button
                    key={file.id}
                    type="button"
                    disabled={busy}
                    onClick={() => void handleDownload(file)}
                    aria-label={`${t("chat.deliverables.download", locale)}: ${getFileBaseName(file.path)}`}
                    className="inline-flex items-center gap-2 rounded-lg border border-border bg-surface-elevated px-2.5 py-1.5 text-left text-xs transition-colors hover:border-primary/50 hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-60"
                  >
                    <FileIcon className={clsx("h-4 w-4 shrink-0", info.colorClass)} aria-hidden="true" />
                    <span className="min-w-0">
                      <span className="block max-w-[14rem] truncate font-medium text-text">
                        {getFileBaseName(file.path)}
                      </span>
                      <span className="block text-[11px] text-text-muted">
                        {formatBytes(file.size, locale)}
                      </span>
                    </span>
                    {busy ? (
                      <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-primary" aria-hidden="true" />
                    ) : (
                      <Download className="h-3.5 w-3.5 shrink-0 text-text-muted" aria-hidden="true" />
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {isUser && (
        <div
          aria-hidden="true"
          className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-border bg-surface-elevated text-text-muted"
        >
          <User className="h-3.5 w-3.5" />
        </div>
      )}
    </article>
  );
}
