/**
 * Expandable sources panel listing all citations and web/knowledge references.
 *
 * Purpose: Provide a filterable overview of all CitationRef items referenced in a task/message.
 * Constraints: Zero `any`, <= 280 LOC, uses Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { BookOpen, ExternalLink, Search, X } from "lucide-react";
import { useMemo, useState } from "react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";
import type { CitationRef } from "@/lib/citations";

export interface SourcesPanelProps {
  readonly sources: readonly CitationRef[];
  readonly title?: string;
  readonly open?: boolean;
  readonly onClose?: () => void;
  readonly onSelectSource?: (source: CitationRef) => void;
  readonly className?: string;
}

/** Panel displaying searchable citation sources with external links. */
export function SourcesPanel({
  sources,
  title = "Sources",
  open = true,
  onClose,
  onSelectSource,
  className,
}: SourcesPanelProps) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return sources;
    return sources.filter(
      (s) =>
        s.title.toLowerCase().includes(q) ||
        s.url.toLowerCase().includes(q) ||
        (s.source?.toLowerCase().includes(q) ?? false) ||
        (s.snippet?.toLowerCase().includes(q) ?? false),
    );
  }, [sources, query]);

  if (!open) return null;

  return (
    <section
      aria-label={title}
      className={twMerge(
        clsx(
          "flex flex-col rounded-xl border border-border bg-surface text-text shadow-panel",
          className,
        ),
      )}
    >
      <header className="flex items-center justify-between gap-2 border-b border-border px-4 py-3">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-primary" aria-hidden="true" />
          <h3 className="text-sm font-semibold">{title}</h3>
          <span className="rounded-full bg-surface-elevated px-2 py-0.5 text-xs text-text-muted">
            {sources.length}
          </span>
        </div>
        {onClose && (
          <Button
            variant="ghost"
            size="icon"
            aria-label="Close sources"
            onClick={onClose}
          >
            <X className="h-4 w-4" />
          </Button>
        )}
      </header>

      {sources.length > 3 && (
        <div className="border-b border-border px-3 py-2">
          <div className="relative flex items-center">
            <Search className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter sources..."
              aria-label="Filter sources"
              className="w-full rounded-md border border-border bg-bg py-1.5 pl-8 pr-3 text-xs text-text placeholder:text-text-muted focus:border-primary focus:outline-none"
            />
          </div>
        </div>
      )}

      <div className="max-h-80 overflow-y-auto p-3">
        {filtered.length === 0 ? (
          <p className="py-6 text-center text-xs text-text-muted">
            No matching sources found.
          </p>
        ) : (
          <ul className="space-y-2">
            {filtered.map((item) => (
              <li key={item.id}>
                <a
                  href={item.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={() => onSelectSource?.(item)}
                  className="block rounded-lg border border-border bg-bg/60 p-2.5 transition-colors hover:border-primary/50 hover:bg-surface-elevated"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2">
                      <span className="inline-flex h-5 min-w-5 shrink-0 items-center justify-center rounded bg-surface-elevated px-1 font-mono text-[11px] font-semibold text-primary">
                        {item.index}
                      </span>
                      <span className="truncate text-xs font-medium text-text">
                        {item.title}
                      </span>
                    </div>
                    <ExternalLink className="h-3.5 w-3.5 shrink-0 text-text-muted" aria-hidden="true" />
                  </div>
                  {item.source && (
                    <div className="mt-1 truncate text-[11px] text-text-muted">
                      {item.source}
                    </div>
                  )}
                  {item.snippet && (
                    <p className="mt-1 line-clamp-2 text-xs text-text-muted">
                      {item.snippet}
                    </p>
                  )}
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
