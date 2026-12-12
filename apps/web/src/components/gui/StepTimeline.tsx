/**
 * Interactive step timeline with masked thumbnails allowing inspection of past GUI actions.
 */

"use client";

export interface GuiTimelineStep {
  readonly id: string;
  readonly stepIndex: number;
  readonly actionKind: string;
  readonly ok: boolean;
  readonly thumbnailUrl?: string | null;
  readonly createdAt?: string;
}

export interface StepTimelineProps {
  readonly steps: readonly GuiTimelineStep[];
  readonly selectedStepIndex: number | null;
  readonly onSelectStep: (stepIndex: number) => void;
}

/** Renders a scrollable list of recorded GUI steps with thumbnail previews. */
export function StepTimeline({
  steps,
  selectedStepIndex,
  onSelectStep,
}: StepTimelineProps) {
  if (steps.length === 0) {
    return (
      <div className="rounded-lg border border-border p-4 text-xs text-text-muted">
        No GUI steps recorded yet.
      </div>
    );
  }

  return (
    <ol
      aria-label="GUI Step Timeline"
      className="flex flex-col gap-2 rounded-lg border border-border bg-surface p-3"
    >
      {steps.map((step) => {
        const isSelected = step.stepIndex === selectedStepIndex;
        return (
          <li key={step.id}>
            <button
              type="button"
              aria-current={isSelected ? "step" : undefined}
              onClick={() => onSelectStep(step.stepIndex)}
              className={`flex w-full items-center gap-3 rounded-md border px-3 py-2 text-left text-xs transition ${
                isSelected
                  ? "border-primary bg-primary/10 font-semibold"
                  : "border-border hover:bg-surface-hover"
              }`}
            >
              {step.thumbnailUrl ? (
                // eslint-disable-next-line @next/next/no-img-element -- dynamic/blob/data-URL step thumbnail
                <img
                  src={step.thumbnailUrl}
                  alt={`Step ${step.stepIndex} thumbnail`}
                  className="h-10 w-16 rounded border border-border object-cover"
                />
              ) : (
                <span className="flex h-10 w-16 items-center justify-center rounded border border-border bg-black/20 text-[10px] text-text-muted">
                  #{step.stepIndex}
                </span>
              )}
              <div className="flex flex-1 flex-col">
                <span>
                  Step {step.stepIndex}: {step.actionKind}
                </span>
                <span className={step.ok ? "text-emerald-600" : "text-red-500"}>
                  {step.ok ? "OK" : "Failed"}
                </span>
              </div>
            </button>
          </li>
        );
      })}
    </ol>
  );
}
