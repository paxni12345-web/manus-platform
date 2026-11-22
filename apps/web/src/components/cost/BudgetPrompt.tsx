/**
 * Mid-run budget overrun prompt offering explicit user choices without auto-approval.
 *
 * Purpose: Pause and let user choose Increase Budget, Reduce Scope, or Stop.
 * Constraints: Zero `any`; NEVER auto-approves budget increase by default.
 */

"use client";

export type BudgetPromptChoice = "increase_budget" | "reduce_scope" | "stop";

export interface BudgetPromptProps {
  readonly open: boolean;
  readonly currentSpendUsd: number;
  readonly capUsd: number;
  readonly suggestedNewCapUsd: number;
  readonly onDecision: (choice: BudgetPromptChoice, newCapUsd?: number) => void;
  readonly className?: string;
}

export function BudgetPrompt({
  open,
  currentSpendUsd,
  capUsd,
  suggestedNewCapUsd,
  onDecision,
  className,
}: BudgetPromptProps) {
  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Budget limit reached"
      className={
        className ??
        "rounded-lg border border-amber-500/50 bg-background p-4 shadow-md text-sm space-y-3"
      }
    >
      <div className="space-y-1">
        <h3 className="font-semibold">Budget limit reached</h3>
        <p className="text-xs text-muted-foreground">
          Current spend ${currentSpendUsd.toFixed(2)} is approaching your ${capUsd.toFixed(2)} cap.
          Choose how to proceed:
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => onDecision("stop")}
          className="rounded border border-border px-3 py-1.5 text-xs font-medium hover:bg-accent"
        >
          Stop task
        </button>
        <button
          type="button"
          onClick={() => onDecision("reduce_scope")}
          className="rounded border border-border px-3 py-1.5 text-xs font-medium hover:bg-accent"
        >
          Reduce scope
        </button>
        <button
          type="button"
          onClick={() => onDecision("increase_budget", suggestedNewCapUsd)}
          className="rounded bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground hover:opacity-90"
        >
          Increase budget to ${suggestedNewCapUsd.toFixed(2)}
        </button>
      </div>
    </div>
  );
}
