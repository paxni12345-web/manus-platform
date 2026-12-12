/**
 * Time-travel slider for scrubbing across sandbox step snapshots with thumbnails.
 */

"use client";

import { Clock, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/Button";

export interface TimelineStep {
  readonly step_seq: number;
  readonly snapshot_id: string;
  readonly tool_name: string;
  readonly label: string;
  readonly thumbnailUrl?: string;
}

export interface TimeTravelSliderProps {
  readonly steps: readonly TimelineStep[];
  readonly currentStep: number;
  readonly onChangeStep: (stepSeq: number, step: TimelineStep) => void;
  readonly onRestore?: (step: TimelineStep) => void;
}

/** Scrubs across recorded step snapshots and displays the active step state. */
export function TimeTravelSlider({
  steps,
  currentStep,
  onChangeStep,
  onRestore,
}: TimeTravelSliderProps) {
  const activeIndex = Math.max(
    0,
    steps.findIndex((s) => s.step_seq === currentStep),
  );
  const active = steps[activeIndex] ?? steps[0];
  if (!active) {
    return (
      <div className="rounded-lg border border-border bg-surface p-4 text-xs text-text-muted">
        No snapshots recorded.
      </div>
    );
  }

  return (
    <section
      aria-label="Time-travel timeline"
      className="space-y-3 rounded-lg border border-border bg-surface p-4"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs text-text-muted">
          <Clock className="h-4 w-4" aria-hidden="true" />
          <span>
            Step {active.step_seq} · {active.tool_name || "snapshot"}
          </span>
        </div>
        {onRestore && (
          <Button
            size="sm"
            variant="ghost"
            leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
            onClick={() => onRestore(active)}
          >
            Restore step {active.step_seq}
          </Button>
        )}
      </div>

      <input
        type="range"
        aria-label="Step timeline slider"
        min={0}
        max={steps.length - 1}
        value={activeIndex}
        onChange={(e) => {
          const next = steps[Number(e.target.value)];
          if (next) {
            onChangeStep(next.step_seq, next);
          }
        }}
        className="w-full accent-primary"
      />

      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-text">{active.label}</p>
          <p className="text-xs text-text-muted">Snapshot: {active.snapshot_id}</p>
        </div>
        {active.thumbnailUrl && (
          // eslint-disable-next-line @next/next/no-img-element -- dynamic/blob/data-URL snapshot thumbnail
          <img
            src={active.thumbnailUrl}
            alt={`Step ${active.step_seq} thumbnail`}
            className="h-12 w-20 rounded border border-border object-cover"
          />
        )}
      </div>
    </section>
  );
}
