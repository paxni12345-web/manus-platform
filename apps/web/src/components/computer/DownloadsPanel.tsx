/**
 * Panel listing files downloaded during a sandbox/browser session.
 *
 * Purpose: Display downloaded filenames, sizes, statuses, and trigger download actions.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { Download, FileDown } from "lucide-react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";

export interface DownloadItem {
  readonly id: string;
  readonly filename: string;
  readonly sizeBytes?: number;
  readonly status: "completed" | "downloading" | "failed";
  readonly url?: string;
}

export interface DownloadsPanelProps {
  readonly downloads: readonly DownloadItem[];
  readonly onDownload?: (item: DownloadItem) => void;
  readonly className?: string;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** List of browser/sandbox downloads with status and save action. */
export function DownloadsPanel({
  downloads,
  onDownload,
  className,
}: DownloadsPanelProps) {
  return (
    <section
      aria-label="Downloads"
      className={twMerge(
        clsx(
          "flex flex-col overflow-hidden rounded-xl border border-border bg-surface text-text shadow-panel",
          className,
        ),
      )}
    >
      <header className="flex items-center justify-between border-b border-border bg-surface-elevated px-3 py-2 text-xs font-semibold">
        <div className="flex items-center gap-2">
          <FileDown className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          <span>Downloads ({downloads.length})</span>
        </div>
      </header>

      {downloads.length === 0 ? (
        <p className="py-8 text-center text-xs text-text-muted">
          No downloaded files yet.
        </p>
      ) : (
        <ul className="divide-y divide-border">
          {downloads.map((item) => (
            <li
              key={item.id}
              className="flex items-center justify-between gap-3 px-3 py-2.5 text-xs"
            >
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium text-text">{item.filename}</p>
                <div className="flex items-center gap-2 text-[11px] text-text-muted">
                  <span
                    className={clsx(
                      "capitalize",
                      item.status === "completed" && "text-success",
                      item.status === "failed" && "text-danger",
                    )}
                  >
                    {item.status}
                  </span>
                  {item.sizeBytes !== undefined && (
                    <span>{formatBytes(item.sizeBytes)}</span>
                  )}
                </div>
              </div>
              {item.status === "completed" && (onDownload || item.url) && (
                <Button
                  variant="outline"
                  size="sm"
                  leftIcon={<Download className="h-3.5 w-3.5" />}
                  onClick={() => onDownload?.(item)}
                >
                  Save
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
