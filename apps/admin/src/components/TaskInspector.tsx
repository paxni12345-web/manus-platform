"use client";

import { useMemo, useState } from "react";
import { Badge, SearchInput, VirtualList } from "@agent/ui";
import { formatDateTime, formatDurationMs, formatUsd } from "../lib/format";

export interface TimelineEntry {
  id: string;
  kind: "step" | "event";
  title: string;
  status?: string;
  timestamp: string;
  durationMs?: number;
  costUsd?: string;
  summary?: string;
}

export interface TaskInspectorProps {
  entries: TimelineEntry[];
  selectedId?: string | null;
  onSelect?: (entry: TimelineEntry) => void;
  height?: number;
}

export function TaskInspector({
  entries,
  selectedId,
  onSelect,
  height = 420,
}: TaskInspectorProps) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entries;
    return entries.filter(
      (item) =>
        item.title.toLowerCase().includes(q) ||
        (item.summary ?? "").toLowerCase().includes(q) ||
        (item.status ?? "").toLowerCase().includes(q),
    );
  }, [entries, query]);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between gap-3">
        <SearchInput
          value={query}
          onChange={setQuery}
          placeholder="Search steps or events..."
          aria-label="Search timeline"
          className="max-w-sm"
        />
        <span className="text-xs text-text-muted">
          {filtered.length} / {entries.length} entries
        </span>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-lg border border-border bg-surface p-6 text-center text-sm text-text-muted">
          No matching steps or events
        </div>
      ) : (
        <VirtualList
          items={filtered}
          height={height}
          estimateSize={() => 68}
          getItemKey={(index) => filtered[index]?.id ?? index}
          ariaLabel="Task execution timeline"
          renderItem={(entry) => {
            const isSelected = selectedId === entry.id;
            return (
              <button
                type="button"
                onClick={() => onSelect?.(entry)}
                className={`flex w-full items-center justify-between gap-3 border-b border-border px-4 py-2.5 text-left transition-colors hover:bg-surface ${
                  isSelected ? "bg-primary/10" : ""
                }`}
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <Badge variant={entry.kind === "step" ? "info" : "neutral"} size="sm">
                      {entry.kind}
                    </Badge>
                    <span className="truncate text-sm font-medium text-text">
                      {entry.title}
                    </span>
                  </div>
                  {entry.summary ? (
                    <p className="mt-0.5 truncate text-xs text-text-muted">{entry.summary}</p>
                  ) : null}
                </div>
                <div className="shrink-0 text-right text-xs text-text-muted">
                  <div>{formatDateTime(entry.timestamp)}</div>
                  <div className="tabular-nums">
                    {entry.durationMs !== undefined ? formatDurationMs(entry.durationMs) : ""}
                    {entry.costUsd ? ` · ${formatUsd(entry.costUsd)}` : ""}
                  </div>
                </div>
              </button>
            );
          }}
        />
      )}
    </div>
  );
}
