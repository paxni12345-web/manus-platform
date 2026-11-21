/**
 * Interactive chip that toggles a list of recalled long-term memories for a message.
 *
 * Purpose: Let users inspect which memories influenced an assistant response.
 * Constraints: Zero `any`, <= 280 LOC, toggles recalled memory list cleanly.
 */

"use client";

import { clsx } from "clsx";
import { Brain, ChevronDown, ChevronUp } from "lucide-react";
import { useState } from "react";
import { twMerge } from "tailwind-merge";

export interface RecalledMemory {
  readonly id: string;
  readonly content: string;
  readonly category?: string;
  readonly score?: number;
}

export interface MemoryRecallChipProps {
  readonly memories: readonly RecalledMemory[];
  readonly defaultExpanded?: boolean;
  readonly onSelectMemory?: (memory: RecalledMemory) => void;
  readonly className?: string;
}

/** Chip showing recalled memory count that toggles the detailed memory list. */
export function MemoryRecallChip({
  memories,
  defaultExpanded = false,
  onSelectMemory,
  className,
}: MemoryRecallChipProps) {
  const [expanded, setExpanded] = useState(defaultExpanded);

  if (memories.length === 0) {
    return null;
  }

  return (
    <div className={twMerge(clsx("inline-flex flex-col items-start gap-2", className))}>
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() => setExpanded((prev) => !prev)}
        className={clsx(
          "inline-flex items-center gap-1.5 rounded-full border border-border bg-surface-elevated px-2.5 py-1 text-xs font-medium text-text transition-colors",
          "hover:border-primary/50 hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
        )}
      >
        <Brain className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
        <span>
          Recalled {memories.length} {memories.length === 1 ? "memory" : "memories"}
        </span>
        {expanded ? (
          <ChevronUp className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
        ) : (
          <ChevronDown className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
        )}
      </button>

      {expanded && (
        <ul
          aria-label="Recalled memories"
          className="w-full max-w-md space-y-1.5 rounded-lg border border-border bg-surface p-2.5 text-xs shadow-panel"
        >
          {memories.map((mem) => (
            <li
              key={mem.id}
              className="rounded-md border border-border/60 bg-bg/60 px-2.5 py-2"
            >
              <div className="flex items-center justify-between gap-2">
                {mem.category && (
                  <span className="rounded bg-surface-elevated px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-text-muted">
                    {mem.category}
                  </span>
                )}
                {mem.score !== undefined && (
                  <span className="ml-auto font-mono text-[10px] text-text-muted">
                    {Math.round(mem.score * 100)}%
                  </span>
                )}
              </div>
              {onSelectMemory ? (
                <button
                  type="button"
                  onClick={() => onSelectMemory(mem)}
                  className="mt-1 text-left text-text hover:text-primary hover:underline"
                >
                  {mem.content}
                </button>
              ) : (
                <p className="mt-1 text-text">{mem.content}</p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
