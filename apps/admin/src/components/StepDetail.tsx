"use client";

import { Badge } from "@agent/ui";
import { formatDurationMs, formatUsd } from "../lib/format";

export interface StepDetailData {
  id: string;
  title: string;
  toolName?: string;
  status: string;
  durationMs: number;
  costUsd: string;
  args: Record<string, unknown>;
  result: Record<string, unknown> | string | null;
}

export interface StepDetailProps {
  step: StepDetailData | null;
}

const SECRET_KEYS = /secret|token|password|api_key|authorization/i;

function sanitizeForDisplay(value: unknown): unknown {
  if (value === null || value === undefined) return value;
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(sanitizeForDisplay);
  if (typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      out[k] = SECRET_KEYS.test(k) ? "[REDACTED]" : sanitizeForDisplay(v);
    }
    return out;
  }
  return value;
}

export function StepDetail({ step }: StepDetailProps) {
  if (!step) {
    return (
      <div className="rounded-lg border border-border bg-surface p-6 text-sm text-text-muted">
        Select a step from the timeline to inspect args, tool results, and cost.
      </div>
    );
  }

  const safeArgs = sanitizeForDisplay(step.args);
  const safeResult = sanitizeForDisplay(step.result);

  return (
    <div className="space-y-4 rounded-lg border border-border bg-surface-elevated p-4 shadow-panel">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
        <div>
          <h3 className="text-base font-semibold text-text">{step.title}</h3>
          {step.toolName ? (
            <p className="text-xs font-mono text-text-muted">tool: {step.toolName}</p>
          ) : null}
        </div>
        <div className="flex items-center gap-2">
          <Badge variant={step.status === "failed" ? "danger" : "success"} size="sm">
            {step.status}
          </Badge>
          <span className="text-xs tabular-nums text-text-muted">
            {formatDurationMs(step.durationMs)} · {formatUsd(step.costUsd)}
          </span>
        </div>
      </div>

      <div>
        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-text-muted">
          Arguments
        </h4>
        <pre className="max-h-48 overflow-auto rounded-md border border-border bg-surface p-3 font-mono text-xs text-text">
          {JSON.stringify(safeArgs, null, 2)}
        </pre>
      </div>

      <div>
        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-text-muted">
          Result
        </h4>
        <pre className="max-h-56 overflow-auto rounded-md border border-border bg-surface p-3 font-mono text-xs text-text">
          {typeof safeResult === "string" ? safeResult : JSON.stringify(safeResult, null, 2)}
        </pre>
      </div>
    </div>
  );
}
