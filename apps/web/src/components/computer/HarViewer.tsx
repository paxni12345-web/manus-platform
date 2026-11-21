/**
 * HTTP Archive (HAR) network inspector with automatic sensitive-header redaction.
 *
 * Purpose: Inspect recorded HTTP requests/responses while redacting Authorization, Cookie, and Set-Cookie.
 * Constraints: Zero `any`, <= 280 LOC, case-insensitive redaction of sensitive headers.
 */

"use client";

import { clsx } from "clsx";
import { Network } from "lucide-react";
import { useState } from "react";
import { twMerge } from "tailwind-merge";

export interface HarHeader {
  readonly name: string;
  readonly value: string;
}

export interface HarEntry {
  readonly id: string;
  readonly method: string;
  readonly url: string;
  readonly status: number;
  readonly timeMs?: number;
  readonly requestHeaders?: readonly HarHeader[];
  readonly responseHeaders?: readonly HarHeader[];
}

export interface HarViewerProps {
  readonly entries: readonly HarEntry[];
  readonly className?: string;
}

const REDACTED_HEADER_NAMES = new Set(["authorization", "cookie", "set-cookie"]);
export const REDACTED_VALUE = "[REDACTED]";

/** Redact sensitive authentication and cookie headers from HAR header lists. */
export function redactHarHeaders(headers: readonly HarHeader[]): readonly HarHeader[] {
  return headers.map((header) =>
    REDACTED_HEADER_NAMES.has(header.name.trim().toLowerCase())
      ? { name: header.name, value: REDACTED_VALUE }
      : header,
  );
}

/** Network HAR viewer displaying requests and redacted headers for the selected entry. */
export function HarViewer({ entries, className }: HarViewerProps) {
  const [selectedId, setSelectedId] = useState<string | null>(entries[0]?.id ?? null);
  const selected = entries.find((e) => e.id === selectedId) ?? entries[0] ?? null;

  return (
    <section
      aria-label="Network HAR viewer"
      className={twMerge(
        clsx(
          "flex flex-col overflow-hidden rounded-xl border border-border bg-surface text-text shadow-panel",
          className,
        ),
      )}
    >
      <header className="flex items-center justify-between border-b border-border bg-surface-elevated px-3 py-2 text-xs">
        <div className="flex items-center gap-2 font-semibold">
          <Network className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          <span>Network ({entries.length})</span>
        </div>
        <span className="text-[11px] text-text-muted">Sensitive headers redacted</span>
      </header>

      {entries.length === 0 ? (
        <p className="py-8 text-center text-xs text-text-muted">
          No network requests recorded.
        </p>
      ) : (
        <div className="grid divide-y divide-border md:grid-cols-2 md:divide-x md:divide-y-0">
          <ul className="max-h-72 divide-y divide-border overflow-y-auto">
            {entries.map((entry) => {
              const isSelected = selected?.id === entry.id;
              return (
                <li key={entry.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(entry.id)}
                    aria-current={isSelected ? "true" : undefined}
                    className={clsx(
                      "flex w-full items-center gap-2 px-3 py-2 text-left text-xs transition-colors",
                      isSelected ? "bg-primary/10 text-primary" : "hover:bg-surface-elevated",
                    )}
                  >
                    <span className="w-12 shrink-0 font-mono font-semibold">
                      {entry.method}
                    </span>
                    <span
                      className={clsx(
                        "w-9 shrink-0 font-mono",
                        entry.status >= 400 ? "text-danger" : "text-success",
                      )}
                    >
                      {entry.status}
                    </span>
                    <span className="min-w-0 flex-1 truncate font-mono text-[11px]">
                      {entry.url}
                    </span>
                    {entry.timeMs !== undefined && (
                      <span className="shrink-0 font-mono text-[11px] text-text-muted">
                        {entry.timeMs}ms
                      </span>
                    )}
                  </button>
                </li>
              );
            })}
          </ul>

          {selected && (
            <div className="max-h-72 space-y-3 overflow-y-auto p-3 text-xs">
              <div>
                <h4 className="mb-1 font-semibold text-text-muted">Request Headers</h4>
                <HeaderTable headers={redactHarHeaders(selected.requestHeaders ?? [])} />
              </div>
              <div>
                <h4 className="mb-1 font-semibold text-text-muted">Response Headers</h4>
                <HeaderTable headers={redactHarHeaders(selected.responseHeaders ?? [])} />
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

function HeaderTable({ headers }: { readonly headers: readonly HarHeader[] }) {
  if (headers.length === 0) {
    return <p className="text-[11px] text-text-muted">None</p>;
  }
  return (
    <dl className="space-y-1 font-mono text-[11px]">
      {headers.map((h, idx) => (
        <div key={`${h.name}-${idx}`} className="flex gap-2">
          <dt className="shrink-0 font-semibold text-text">{h.name}:</dt>
          <dd className="min-w-0 break-all text-text-muted">{h.value}</dd>
        </div>
      ))}
    </dl>
  );
}
