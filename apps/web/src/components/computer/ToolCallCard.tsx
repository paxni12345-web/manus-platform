/**
 * Collapsible card summarizing a single agent tool call, args preview, result output, and duration.
 *
 * Purpose: Surface tool execution state compactly while allowing users to expand truncated outputs/args.
 * Constraints: Zero `any`, accessible disclosures, localized "ดูเพิ่ม" / "Show more", < 180 LOC.
 */

"use client";

import type { JsonDict } from "@agent/contracts";
import { clsx } from "clsx";
import { AlertCircle, CheckCircle2, ChevronDown, ChevronUp, Loader2, Wrench } from "lucide-react";
import { useState } from "react";

import type { Locale } from "@/i18n/config";
import type { ToolCallEntry } from "@/lib/event-reducer";
import { formatDuration } from "@/lib/format";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

const DEFAULT_MAX_OUTPUT_CHARS = 200;

export interface ToolCallCardProps {
  readonly entry: ToolCallEntry;
  readonly maxOutputChars?: number;
  readonly locale?: Locale;
  readonly defaultExpandedArgs?: boolean;
  readonly className?: string;
}

function summarizeArgs(args: JsonDict): string {
  const keys = Object.keys(args);
  if (keys.length === 0) return "";
  const pairs = keys.slice(0, 3).map((key) => {
    const val = args[key];
    const rendered = typeof val === "string" ? val : JSON.stringify(val);
    const shortVal = rendered.length > 48 ? `${rendered.slice(0, 48)}...` : rendered;
    return `${key}: ${shortVal}`;
  });
  return keys.length > 3 ? `${pairs.join(" · ")} (+${keys.length - 3})` : pairs.join(" · ");
}

function computeDurationMs(startedAt: string, finishedAt: string | null): number | null {
  if (!finishedAt) return null;
  const start = Date.parse(startedAt);
  const end = Date.parse(finishedAt);
  if (Number.isNaN(start) || Number.isNaN(end) || end < start) return null;
  return end - start;
}

/** Renders tool name, compact args preview, live/completed status, duration, and expandable result. */
export function ToolCallCard({
  entry,
  maxOutputChars = DEFAULT_MAX_OUTPUT_CHARS,
  locale: localeProp,
  defaultExpandedArgs = false,
  className,
}: ToolCallCardProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const locale = localeProp ?? storeLocale;

  const [showFullOutput, setShowFullOutput] = useState(false);
  const [showArgs, setShowArgs] = useState(defaultExpandedArgs);

  const argsSummary = summarizeArgs(entry.argsPreview);
  const durationMs = computeDurationMs(entry.startedAt, entry.finishedAt);
  const isTruncated = entry.outputPreview.length > maxOutputChars;
  const displayedOutput =
    isTruncated && !showFullOutput
      ? `${entry.outputPreview.slice(0, maxOutputChars)}...`
      : entry.outputPreview;

  return (
    <article
      aria-label={entry.tool}
      className={clsx("rounded-md border border-border bg-surface p-3 text-xs", className)}
    >
      <header className="flex items-start justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <Wrench className="h-3.5 w-3.5 shrink-0 text-text-muted" aria-hidden="true" />
          <span className="truncate font-mono font-semibold text-text">{entry.tool}</span>
          {argsSummary && (
            <span className="hidden truncate font-mono text-[11px] text-text-muted sm:inline">
              {argsSummary}
            </span>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {durationMs !== null && (
            <span className="font-mono text-[11px] text-text-muted">
              {formatDuration(durationMs, locale)}
            </span>
          )}
          {entry.status === "running" ? (
            <span className="inline-flex items-center gap-1 text-info">
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              <span>{t("task.status.running", locale)}</span>
            </span>
          ) : entry.status === "ok" ? (
            <CheckCircle2 className="h-4 w-4 text-success" aria-label={t("task.status.done", locale)} />
          ) : (
            <AlertCircle className="h-4 w-4 text-danger" aria-label={t("task.status.failed", locale)} />
          )}
        </div>
      </header>

      {Object.keys(entry.argsPreview).length > 0 && (
        <div className="mt-2">
          <button
            type="button"
            onClick={() => setShowArgs((prev) => !prev)}
            aria-expanded={showArgs}
            className="inline-flex items-center gap-1 text-[11px] font-medium text-text-muted hover:text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {showArgs ? <ChevronUp className="h-3 w-3" aria-hidden="true" /> : <ChevronDown className="h-3 w-3" aria-hidden="true" />}
            <span>args</span>
          </button>
          {showArgs && (
            <pre className="mt-1.5 overflow-x-auto rounded bg-surface-elevated p-2 font-mono text-[11px] text-text">
              {JSON.stringify(entry.argsPreview, null, 2)}
            </pre>
          )}
        </div>
      )}

      {entry.outputPreview && (
        <div className="mt-2 rounded bg-bg p-2">
          <pre className="whitespace-pre-wrap break-words font-mono text-[11px] text-text">
            {displayedOutput}
          </pre>
          {isTruncated && (
            <button
              type="button"
              onClick={() => setShowFullOutput((prev) => !prev)}
              aria-expanded={showFullOutput}
              className="mt-1.5 font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              {showFullOutput ? t("common.showLess", locale) : t("common.showMore", locale)}
            </button>
          )}
        </div>
      )}

      {entry.error && (
        <p role="alert" className="mt-2 rounded border border-danger/30 bg-danger/10 px-2 py-1.5 text-[11px] text-danger">
          {entry.error.message}
        </p>
      )}
    </article>
  );
}
