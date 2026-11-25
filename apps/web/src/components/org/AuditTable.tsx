/**
 * Filterable audit log table with actor/action search and empty state.
 *
 * Constraints: Strict TypeScript (zero `any`), <= 300 LOC.
 */

"use client";

import { Search } from "lucide-react";
import { useMemo, useState } from "react";

export interface AuditLogEntry {
  readonly id: string;
  readonly actor: string;
  readonly action: string;
  readonly target: string;
  readonly ip?: string | null;
  readonly created_at: string;
}

export interface AuditTableProps {
  readonly entries: readonly AuditLogEntry[];
  readonly onFilterChange?: (filters: {
    readonly actor: string;
    readonly action: string;
  }) => void;
}

/** Audit log table with actor and action filters. */
export function AuditTable({ entries, onFilterChange }: AuditTableProps) {
  const [actorQuery, setActorQuery] = useState<string>("");
  const [actionQuery, setActionQuery] = useState<string>("");

  const filtered = useMemo(() => {
    const a = actorQuery.trim().toLowerCase();
    const act = actionQuery.trim().toLowerCase();
    return entries.filter((row) => {
      if (a && !row.actor.toLowerCase().includes(a)) return false;
      if (act && !row.action.toLowerCase().includes(act)) return false;
      return true;
    });
  }, [entries, actorQuery, actionQuery]);

  function handleActorChange(value: string) {
    setActorQuery(value);
    onFilterChange?.({ actor: value, action: actionQuery });
  }

  function handleActionChange(value: string) {
    setActionQuery(value);
    onFilterChange?.({ actor: actorQuery, action: value });
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="relative block text-xs font-medium text-text-muted">
          <span className="sr-only">Filter by actor</span>
          <Search
            className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-text-muted"
            aria-hidden="true"
          />
          <input
            type="text"
            value={actorQuery}
            onChange={(e) => handleActorChange(e.target.value)}
            placeholder="Filter by actor..."
            aria-label="Filter by actor"
            className="w-full rounded-md border border-border bg-surface py-1.5 pl-9 pr-3 text-sm text-text"
          />
        </label>

        <label className="relative block text-xs font-medium text-text-muted">
          <span className="sr-only">Filter by action</span>
          <Search
            className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-text-muted"
            aria-hidden="true"
          />
          <input
            type="text"
            value={actionQuery}
            onChange={(e) => handleActionChange(e.target.value)}
            placeholder="Filter by action (e.g. sso.login)..."
            aria-label="Filter by action"
            className="w-full rounded-md border border-border bg-surface py-1.5 pl-9 pr-3 text-sm text-text"
          />
        </label>
      </div>

      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border bg-surface-elevated text-xs text-text-muted">
            <tr>
              <th className="px-4 py-2.5 font-medium">Timestamp</th>
              <th className="px-4 py-2.5 font-medium">Actor</th>
              <th className="px-4 py-2.5 font-medium">Action</th>
              <th className="px-4 py-2.5 font-medium">Target</th>
              <th className="px-4 py-2.5 font-medium">IP</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {filtered.length === 0 ? (
              <tr>
                <td
                  colSpan={5}
                  className="px-4 py-6 text-center text-xs text-text-muted"
                >
                  No audit records match the current filters.
                </td>
              </tr>
            ) : (
              filtered.map((row) => (
                <tr key={row.id} className="hover:bg-surface-elevated/60">
                  <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs text-text-muted">
                    {row.created_at}
                  </td>
                  <td className="px-4 py-2.5 text-xs font-medium text-text">
                    {row.actor}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs text-primary">
                    {row.action}
                  </td>
                  <td className="px-4 py-2.5 text-xs text-text">{row.target}</td>
                  <td className="px-4 py-2.5 font-mono text-xs text-text-muted">
                    {row.ip ?? "—"}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
