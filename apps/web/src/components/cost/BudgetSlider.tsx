/**
 * Per-task budget slider capped at account ceiling with estimated quality indicator.
 *
 * Purpose: Let users tune task budget while clamping values above accountCeilingUsd.
 * Constraints: Zero `any`, accessible slider, strict ceiling clamping.
 */

"use client";

export interface BudgetSliderProps {
  readonly valueUsd: number;
  readonly minUsd?: number;
  readonly maxUsd: number;
  readonly accountCeilingUsd: number;
  readonly stepUsd?: number;
  readonly onChange: (nextUsd: number) => void;
  readonly className?: string;
}

function clampBudget(raw: number, minUsd: number, effectiveMax: number): number {
  if (!Number.isFinite(raw)) return minUsd;
  return Math.min(effectiveMax, Math.max(minUsd, Number(raw.toFixed(2))));
}

function qualityLabel(valueUsd: number, effectiveMax: number): string {
  const ratio = effectiveMax > 0 ? valueUsd / effectiveMax : 1;
  if (ratio >= 0.75) return "High depth & full verification";
  if (ratio >= 0.4) return "Balanced depth & speed";
  return "Economy mode (focused scope)";
}

export function BudgetSlider({
  valueUsd,
  minUsd = 0.05,
  maxUsd,
  accountCeilingUsd,
  stepUsd = 0.05,
  onChange,
  className,
}: BudgetSliderProps) {
  const effectiveMax = Math.max(minUsd, Math.min(maxUsd, accountCeilingUsd));
  const clampedValue = clampBudget(valueUsd, minUsd, effectiveMax);

  return (
    <div className={className ?? "space-y-2 rounded-lg border border-border p-3 text-sm"}>
      <div className="flex items-center justify-between">
        <label htmlFor="task-budget-slider" className="font-medium">
          Task Budget Cap
        </label>
        <span data-testid="budget-slider-value" className="font-mono font-semibold">
          ${clampedValue.toFixed(2)}
        </span>
      </div>
      <input
        id="task-budget-slider"
        type="range"
        min={minUsd}
        max={effectiveMax}
        step={stepUsd}
        value={clampedValue}
        aria-label="Task Budget Cap"
        onChange={(e) => {
          const parsed = Number.parseFloat(e.target.value);
          onChange(clampBudget(parsed, minUsd, effectiveMax));
        }}
        className="w-full cursor-pointer"
      />
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span>{qualityLabel(clampedValue, effectiveMax)}</span>
        <span>Account limit: ${accountCeilingUsd.toFixed(2)}</span>
      </div>
    </div>
  );
}
