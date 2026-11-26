"use client";

import React from "react";

export interface DatasetCardProps {
  readonly id: string;
  readonly name: string;
  readonly version: string;
  readonly rowCount: number;
  readonly cardKey: string;
  readonly createdBy: string;
  readonly recipeSummary: string;
}

/** Governance card summarizing a versioned MLOps dataset and its lineage metadata. */
export function DatasetCard({
  id,
  name,
  version,
  rowCount,
  cardKey,
  createdBy,
  recipeSummary,
}: DatasetCardProps) {
  return (
    <article className="space-y-2 rounded border border-border bg-surface p-4 text-xs">
      <header className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-text">
          {name} <span className="font-mono text-text-muted">{version}</span>
        </h3>
        <span className="rounded bg-surface-muted px-2 py-0.5 font-medium text-text">
          {rowCount} rows
        </span>
      </header>
      <p className="text-text-muted">{recipeSummary}</p>
      <footer className="flex items-center justify-between text-text-muted">
        <span>Owner: {createdBy}</span>
        <span className="font-mono">
          {id} · {cardKey}
        </span>
      </footer>
    </article>
  );
}
