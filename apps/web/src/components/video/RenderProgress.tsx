/**
 * Video render job progress indicator with cancellation control.
 */

"use client";

import { XCircle } from "lucide-react";

import { Button } from "@/components/ui/Button";

export type RenderJobState =
  | "queued"
  | "running"
  | "completed"
  | "cancelled"
  | "failed";

export interface RenderProgressProps {
  readonly jobId: string;
  readonly state: RenderJobState;
  readonly progressPct?: number;
  readonly outputKey?: string | null;
  readonly onCancel?: (jobId: string) => void | Promise<void>;
}

/** Displays asynchronous render job progress and allows cancelling active jobs. */
export function RenderProgress({
  jobId,
  state,
  progressPct = 0,
  outputKey,
  onCancel,
}: RenderProgressProps) {
  const clamped = Math.max(0, Math.min(100, progressPct));
  const canCancel = state === "queued" || state === "running";

  return (
    <section
      aria-label="Render progress"
      className="flex flex-col gap-2 rounded-lg border border-border bg-surface p-4"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-text">
          Render Job · <span className="capitalize">{state}</span>
        </span>
        {canCancel && onCancel && (
          <Button
            size="sm"
            variant="ghost"
            leftIcon={<XCircle className="h-3.5 w-3.5" />}
            onClick={() => void onCancel(jobId)}
          >
            Cancel Render
          </Button>
        )}
      </div>

      <div
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={state === "completed" ? 100 : clamped}
        className="h-2 w-full overflow-hidden rounded-full bg-surface-muted"
      >
        <div
          style={{ width: `${state === "completed" ? 100 : clamped}%` }}
          className="h-full bg-emerald-500 transition-all"
        />
      </div>

      {outputKey && (
        <p className="text-xs text-text-muted">Output: {outputKey}</p>
      )}
    </section>
  );
}
