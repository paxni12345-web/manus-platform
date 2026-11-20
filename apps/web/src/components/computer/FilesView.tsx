/**
 * Workspace recent files view sorting task files newest-first and supporting click-to-open.
 *
 * Purpose: Display newly created/modified workspace artifacts in Computer -> Files sorted by timestamp.
 * Constraints: Zero `any`, accessible list buttons, < 160 LOC.
 */

"use client";

import type { FileRef } from "@agent/contracts";
import { clsx } from "clsx";
import { Download, FolderOpen } from "lucide-react";
import { useMemo } from "react";

import type { Locale } from "@/i18n/config";
import { apiClient } from "@/lib/api-client";
import { getFileIconInfo } from "@/lib/file-icons";
import { formatBytes, formatRelativeTime } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

export interface FilesViewProps {
  readonly files?: readonly FileRef[];
  readonly selectedFileId?: string | null;
  readonly onSelectFile?: (file: FileRef) => void;
  readonly onDownloadFile?: (file: FileRef) => void;
  readonly locale?: Locale;
  readonly className?: string;
}

function parseTimestampMs(ts?: string | null): number {
  if (!ts) return -1;
  const parsed = Date.parse(ts);
  return Number.isNaN(parsed) ? -1 : parsed;
}

/** Sort workspace files by created_at descending (newest first), then path ascending. */
export function sortFilesByRecency(files: readonly FileRef[]): readonly FileRef[] {
  return [...files].sort((a, b) => {
    const diff = parseTimestampMs(b.created_at) - parseTimestampMs(a.created_at);
    if (diff !== 0) return diff;
    return a.path.localeCompare(b.path);
  });
}

function fileBasename(path: string): string {
  const parts = path.split("/");
  return parts[parts.length - 1] || path;
}

/** Displays workspace files sorted by most recently changed with icon metadata and open/download actions. */
export function FilesView({
  files: filesProp,
  selectedFileId,
  onSelectFile,
  onDownloadFile,
  locale: localeProp,
  className,
}: FilesViewProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const storeFiles = useTaskStore((s) => s.execution.files);
  const locale = localeProp ?? storeLocale;

  const sortedFiles = useMemo(
    () => sortFilesByRecency(filesProp ?? storeFiles),
    [filesProp, storeFiles],
  );

  const handleOpen = (file: FileRef) => {
    if (onSelectFile) {
      onSelectFile(file);
      return;
    }
    void apiClient.getFileSignedUrl(file.id).then((signed) => {
      if (typeof window !== "undefined") {
        window.open(signed.url, "_blank", "noopener,noreferrer");
      }
    }).catch(() => undefined);
  };

  const handleDownload = (file: FileRef) => {
    if (onDownloadFile) {
      onDownloadFile(file);
      return;
    }
    void apiClient.getFileSignedUrl(file.id).then((signed) => {
      if (typeof window !== "undefined") {
        window.open(signed.url, "_blank", "noopener,noreferrer");
      }
    }).catch(() => undefined);
  };

  return (
    <section
      aria-label={t("computer.tabs.files", locale)}
      className={clsx("flex h-full flex-col overflow-hidden rounded-md border border-border bg-surface", className)}
    >
      <header className="flex items-center justify-between border-b border-border bg-surface-elevated px-3 py-2 text-xs">
        <span className="font-medium text-text">{t("computer.files.treeTitle", locale)}</span>
        <span className="font-mono text-text-muted">{sortedFiles.length}</span>
      </header>

      {sortedFiles.length === 0 ? (
        <div className="flex flex-1 flex-col items-center justify-center gap-2 p-6 text-center text-xs text-text-muted">
          <FolderOpen className="h-6 w-6 opacity-60" aria-hidden="true" />
          <span>{t("computer.files.empty", locale)}</span>
        </div>
      ) : (
        <ul className="flex-1 divide-y divide-border/60 overflow-y-auto">
          {sortedFiles.map((file) => {
            const info = getFileIconInfo(file.path, file.mime);
            const Icon = info.icon;
            const selected = file.id === selectedFileId;
            return (
              <li key={file.id} className={clsx("flex items-center gap-2 px-3 py-2 transition-colors", selected ? "bg-surface-elevated" : "hover:bg-surface-elevated/50")}>
                <button
                  type="button"
                  onClick={() => handleOpen(file)}
                  aria-pressed={selectedFileId !== undefined ? selected : undefined}
                  className="flex min-w-0 flex-1 items-center gap-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <Icon className={clsx("h-4 w-4 shrink-0", info.colorClass)} aria-hidden="true" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs font-medium text-text">{fileBasename(file.path)}</span>
                    <span className="block truncate font-mono text-[11px] text-text-muted">{file.path}</span>
                  </span>
                  <span className="hidden shrink-0 text-right text-[11px] text-text-muted sm:block">
                    <span className="block">{formatBytes(file.size, locale)}</span>
                    <span className="block">{file.created_at ? formatRelativeTime(file.created_at, locale) : "-"}</span>
                  </span>
                </button>

                <button
                  type="button"
                  onClick={() => handleDownload(file)}
                  aria-label={`${t("common.download", locale)} ${fileBasename(file.path)}`}
                  title={t("common.download", locale)}
                  className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded border border-border text-text-muted hover:bg-bg hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
