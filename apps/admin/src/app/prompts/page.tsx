"use client";

import React, { useState } from "react";

export interface PromptVersionEntry {
  readonly id: string;
  readonly name: string;
  readonly version: string;
  readonly owner: string;
  readonly status: "draft" | "active" | "archived";
  readonly evalScore: number;
  readonly diffSummary: string;
}

const DEFAULT_PROMPTS: readonly PromptVersionEntry[] = [
  {
    id: "pv-1",
    name: "planner-system",
    version: "v1.0",
    owner: "ml-team",
    status: "archived",
    evalScore: 0.89,
    diffSummary: "Initial structured planning prompt.",
  },
  {
    id: "pv-2",
    name: "planner-system",
    version: "v1.1",
    owner: "ml-team",
    status: "active",
    evalScore: 0.94,
    diffSummary: "+Added tool retry budget and explicit verification step.",
  },
];

/** Admin prompt registry page displaying versions, eval scores, and diffs. */
export default function AdminPromptsPage() {
  const [selectedId, setSelectedId] = useState<string>(DEFAULT_PROMPTS[1]?.id ?? "pv-2");
  const selected = DEFAULT_PROMPTS.find((p) => p.id === selectedId) ?? DEFAULT_PROMPTS[0];

  return (
    <main className="space-y-4 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Prompt Versions &amp; Diffs</h1>
        <p className="text-xs text-text-muted">
          Track versioned system prompts, linked eval scores, and change diffs.
        </p>
      </header>

      <ul className="space-y-2">
        {DEFAULT_PROMPTS.map((pv) => (
          <li
            key={pv.id}
            className="flex items-center justify-between rounded border border-border bg-surface p-3 text-xs"
          >
            <div>
              <p className="font-semibold text-text">
                {pv.name} ({pv.version}) · {pv.status}
              </p>
              <p className="text-text-muted">
                Owner: {pv.owner} · Eval: {(pv.evalScore * 100).toFixed(1)}%
              </p>
            </div>
            <button
              type="button"
              onClick={() => setSelectedId(pv.id)}
              className="rounded border border-border px-3 py-1 text-text"
            >
              Inspect Diff
            </button>
          </li>
        ))}
      </ul>

      {selected && (
        <section className="rounded border border-border bg-surface p-4 text-xs">
          <h2 className="font-semibold text-text">
            Diff: {selected.name} {selected.version}
          </h2>
          <pre className="mt-2 whitespace-pre-wrap font-mono text-text-muted">
            {selected.diffSummary}
          </pre>
        </section>
      )}
    </main>
  );
}
