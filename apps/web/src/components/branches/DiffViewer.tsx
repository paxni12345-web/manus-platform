/**
 * Safe file diff viewer between branches or steps, summarizing oversized diffs.
 */

"use client";

import { FileDiff } from "lucide-react";

export interface DiffFileEntry {
  readonly path: string;
  readonly additions: number;
  readonly deletions: number;
  readonly sizeBytes: number;
  readonly patch: string;
}

export interface DiffViewerProps {
  readonly files: readonly DiffFileEntry[];
  readonly maxPreviewBytes?: number;
  readonly maxLines?: number;
}

const DEFAULT_MAX_BYTES = 16_384;
const DEFAULT_MAX_LINES = 200;

/** Displays file-level diffs and collapses oversized files into a safe summary. */
export function DiffViewer({
  files,
  maxPreviewBytes = DEFAULT_MAX_BYTES,
  maxLines = DEFAULT_MAX_LINES,
}: DiffViewerProps) {
  if (files.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-4 text-xs text-text-muted">
        No file differences.
      </div>
    );
  }

  return (
    <div className="space-y-3" aria-label="Branch diff viewer">
      {files.map((file) => {
        const lineCount = file.patch ? file.patch.split("\n").length : 0;
        const isOversized =
          file.sizeBytes > maxPreviewBytes ||
          file.patch.length > maxPreviewBytes ||
          lineCount > maxLines;

        return (
          <section
            key={file.path}
            className="rounded-lg border border-border bg-surface p-3"
          >
            <header className="mb-2 flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <FileDiff className="h-4 w-4 text-text-muted" aria-hidden="true" />
                <span className="font-mono text-xs font-medium text-text">
                  {file.path}
                </span>
              </div>
              <span className="text-xs text-text-muted">
                +{file.additions} / -{file.deletions} ({file.sizeBytes} bytes)
              </span>
            </header>

            {isOversized ? (
              <p className="rounded bg-surface-muted p-2 text-xs text-text-muted">
                Oversized diff summary: {file.additions} additions, {file.deletions}{" "}
                deletions ({file.sizeBytes} bytes). Inline patch omitted.
              </p>
            ) : (
              <pre className="overflow-x-auto rounded bg-surface-muted p-2 font-mono text-xs text-text">
                {file.patch}
              </pre>
            )}
          </section>
        );
      })}
    </div>
  );
}
