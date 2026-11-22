/**
 * Pre-submit cost estimate banner showing min/likely/max range and quick adjust action.
 *
 * Purpose: Surface readable cost expectations without blocking task submission.
 * Constraints: Zero `any`, accessible region, non-blocking inline banner.
 */

"use client";

import { useId } from "react";

export interface CostEstimateBannerProps {
  readonly minUsd: number;
  readonly likelyUsd: number;
  readonly maxUsd: number;
  readonly confidence: number;
  readonly onAdjustBudget?: () => void;
  readonly className?: string;
}

export function CostEstimateBanner({
  minUsd,
  likelyUsd,
  maxUsd,
  confidence,
  onAdjustBudget,
  className,
}: CostEstimateBannerProps) {
  const headingId = useId();
  const confidencePct = Math.round(Math.max(0, Math.min(1, confidence)) * 100);

  return (
    <section
      aria-labelledby={headingId}
      data-testid="cost-estimate-banner"
      className={className ?? "rounded-lg border border-border bg-muted/40 p-3 text-sm"}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span id={headingId} className="font-medium">
            Estimated cost: ${likelyUsd.toFixed(2)}
          </span>{" "}
          <span className="text-muted-foreground">
            (range ${minUsd.toFixed(2)} – ${maxUsd.toFixed(2)}, {confidencePct}% confidence)
          </span>
        </div>
        {onAdjustBudget ? (
          <button
            type="button"
            onClick={onAdjustBudget}
            className="rounded border border-border px-2.5 py-1 text-xs font-medium hover:bg-accent"
          >
            Adjust budget
          </button>
        ) : null}
      </div>
    </section>
  );
}
