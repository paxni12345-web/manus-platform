/**
 * Actionable cost-saving suggestions with explicit quality trade-off disclosures.
 *
 * Purpose: Surface safe optimizations so users can lower spend knowingly.
 * Constraints: Zero `any`, only renders tips that preserve safety and verification.
 */

"use client";

export interface SavingsTipItem {
  readonly id: string;
  readonly title: string;
  readonly estimatedSavingsUsd: number;
  readonly tradeoff: string;
  readonly preservesSafetyAndVerify?: boolean;
}

export interface SavingsTipsProps {
  readonly tips: readonly SavingsTipItem[];
  readonly onApplyTip?: (tipId: string) => void;
  readonly className?: string;
}

export function SavingsTips({ tips, onApplyTip, className }: SavingsTipsProps) {
  const safeTips = tips.filter((tip) => tip.preservesSafetyAndVerify !== false);

  return (
    <section
      aria-label="Savings tips"
      className={className ?? "rounded-lg border border-border p-3 text-sm"}
    >
      <h3 className="mb-2 font-medium">Ways to save</h3>
      {safeTips.length === 0 ? (
        <p className="text-xs text-muted-foreground">No optimizations available.</p>
      ) : (
        <ul className="space-y-2">
          {safeTips.map((tip) => (
            <li
              key={tip.id}
              className="flex items-start justify-between gap-2 rounded border border-border/60 p-2"
            >
              <div>
                <div className="font-medium">
                  {tip.title}{" "}
                  <span className="text-xs text-emerald-600 dark:text-emerald-400">
                    (-${tip.estimatedSavingsUsd.toFixed(2)})
                  </span>
                </div>
                <p className="text-xs text-muted-foreground">{tip.tradeoff}</p>
              </div>
              {onApplyTip ? (
                <button
                  type="button"
                  onClick={() => onApplyTip(tip.id)}
                  className="shrink-0 rounded border border-border px-2 py-1 text-xs hover:bg-accent"
                >
                  Apply
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
