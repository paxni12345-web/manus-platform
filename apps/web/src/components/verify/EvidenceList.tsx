/**
 * EvidenceList displays verification evidence items (images, file snippets, links).
 *
 * Purpose: Render structured EvidenceRef records with accessible labels and safe external links.
 * Constraints: Zero `any`, <= 150 LOC.
 */

import React from "react";

export interface EvidenceRef {
  id: string;
  kind: string;
  path?: string;
  sha256?: string;
  snippet?: string;
  source_url?: string | null;
  byte_size?: number;
  truncated?: boolean;
}

export interface EvidenceListProps {
  evidence: EvidenceRef[];
  title?: string;
}

export function EvidenceList({
  evidence,
  title = "Evidence",
}: EvidenceListProps): React.ReactElement {
  if (evidence.length === 0) {
    return (
      <p className="text-xs text-muted-foreground" role="status">
        No evidence recorded.
      </p>
    );
  }

  return (
    <section aria-label={title} className="space-y-2">
      <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        {title}
      </h4>
      <ul className="space-y-2" role="list" aria-label={title}>
        {evidence.map((item) => (
          <li
            key={item.id}
            className="rounded-md border border-border bg-muted/30 p-2 text-xs"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-medium uppercase text-foreground">
                {item.kind}
              </span>
              {item.path ? (
                <code className="truncate text-[11px] text-muted-foreground">
                  {item.path}
                </code>
              ) : null}
            </div>
            {item.snippet ? (
              <pre className="mt-1 overflow-x-auto whitespace-pre-wrap rounded bg-background p-1.5 text-[11px]">
                {item.snippet}
              </pre>
            ) : null}
            {item.source_url ? (
              <a
                href={item.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-1 inline-block text-primary underline"
              >
                {item.source_url}
              </a>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}
