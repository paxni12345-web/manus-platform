"use client";

import React, { useState } from "react";

export interface TaskInspectorPanelProps {
  readonly taskId: string;
  readonly status: string;
  readonly promptPreview: string;
}

/** Support task inspector with prompt/output content masked by default. */
export function TaskInspectorPanel({
  taskId,
  status,
  promptPreview,
}: TaskInspectorPanelProps) {
  const [revealed, setRevealed] = useState(false);

  return (
    <section className="space-y-3 rounded border border-border bg-surface p-4 text-sm">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="font-semibold text-text">Task Inspector ({taskId})</h3>
          <p className="text-xs text-text-muted">State: {status}</p>
        </div>
        <button
          type="button"
          onClick={() => setRevealed((prev) => !prev)}
          className="rounded border border-border px-2.5 py-1 text-xs font-medium text-text"
        >
          {revealed ? "Mask Content" : "Reveal Content"}
        </button>
      </div>
      <div className="rounded border border-border bg-bg p-3 font-mono text-xs text-text">
        {revealed ? promptPreview : "[CONTENT REDACTED BY DEFAULT — CLICK REVEAL TO INSPECT]"}
      </div>
    </section>
  );
}
