/**
 * Team blackboard panel displaying versioned shared facts, files, and conflicts.
 */

"use client";

import { Layers } from "lucide-react";

export interface TeamBoardEntry {
  readonly id: string;
  readonly key: string;
  readonly version: number;
  readonly authorRole: string;
  readonly valueRef: string;
  readonly updatedAt: string;
}

export interface TeamBoardProps {
  readonly entries: readonly TeamBoardEntry[];
}

/** Displays versioned blackboard entries authored by team roles. */
export function TeamBoard({ entries }: TeamBoardProps) {
  return (
    <section
      aria-label="Team blackboard"
      className="rounded-lg border border-border bg-surface p-4"
    >
      <div className="mb-3 flex items-center gap-2">
        <Layers className="h-4 w-4 text-text-muted" aria-hidden="true" />
        <h2 className="text-sm font-semibold text-text">Team Blackboard</h2>
      </div>

      {entries.length === 0 ? (
        <p className="text-xs text-text-muted">No blackboard entries yet.</p>
      ) : (
        <ul className="divide-y divide-border">
          {entries.map((entry) => (
            <li key={entry.id} className="flex items-start justify-between gap-3 py-2">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-text">{entry.key}</p>
                <p className="truncate font-mono text-xs text-text-muted">
                  {entry.valueRef}
                </p>
              </div>
              <div className="shrink-0 text-right text-xs text-text-muted">
                <span className="rounded bg-surface-muted px-1.5 py-0.5 font-mono">
                  v{entry.version}
                </span>
                <p className="mt-1">{entry.authorRole}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
