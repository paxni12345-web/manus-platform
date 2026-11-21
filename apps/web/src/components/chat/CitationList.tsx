/**
 * Inline/footer citation list component rendering resolved CitationRef items.
 *
 * Purpose: Display numbered source citations with title, optional snippet, and external link.
 * Constraints: Zero `any`, <= 280 LOC, uses CitationRef from `@/lib/citations`.
 */

"use client";

import { clsx } from "clsx";
import { ExternalLink } from "lucide-react";
import { twMerge } from "tailwind-merge";

import type { CitationRef } from "@/lib/citations";

export interface CitationListProps {
  readonly citations: readonly CitationRef[];
  readonly onSelect?: (citation: CitationRef) => void;
  readonly compact?: boolean;
  readonly className?: string;
}

/** Render numbered citation links resolved from assistant output. */
export function CitationList({
  citations,
  onSelect,
  compact = false,
  className,
}: CitationListProps) {
  if (citations.length === 0) {
    return null;
  }

  return (
    <div
      aria-label="Citations"
      className={twMerge(clsx("flex flex-col gap-1.5", className))}
    >
      <div className="text-xs font-medium text-text-muted">
        Sources ({citations.length})
      </div>
      <ol className={clsx("flex flex-wrap gap-1.5", !compact && "flex-col")}>
        {citations.map((citation) => (
          <li key={citation.id}>
            <a
              href={citation.url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => onSelect?.(citation)}
              className={clsx(
                "group flex items-start gap-2 rounded-md border border-border bg-surface px-2.5 py-1.5 text-xs transition-colors",
                "hover:border-primary/50 hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
              )}
            >
              <span className="inline-flex h-4 min-w-4 shrink-0 items-center justify-center rounded bg-surface-elevated px-1 font-mono text-[10px] font-semibold text-primary">
                [{citation.index}]
              </span>
              <span className="min-w-0 flex-1">
                <span className="flex items-center gap-1 font-medium text-text group-hover:text-primary">
                  <span className="truncate">{citation.title}</span>
                  <ExternalLink className="h-3 w-3 shrink-0 opacity-60" aria-hidden="true" />
                </span>
                {!compact && citation.source && (
                  <span className="block truncate text-[11px] text-text-muted">
                    {citation.source}
                  </span>
                )}
                {!compact && citation.snippet && (
                  <span className="mt-0.5 line-clamp-2 block text-[11px] text-text-muted">
                    {citation.snippet}
                  </span>
                )}
              </span>
            </a>
          </li>
        ))}
      </ol>
    </div>
  );
}
