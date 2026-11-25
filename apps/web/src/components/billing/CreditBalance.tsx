/**
 * Credit balance card displaying available credits, active holds, and runway forecast.
 *
 * Purpose: Show real-time credit status and estimated days remaining.
 * Constraints: Zero `any`, <= 110 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Coins, Lock, TrendingDown } from "lucide-react";

import { Button } from "@/components/ui/Button";
import type { CreditBalanceState } from "@/hooks/use-billing";

export interface CreditBalanceProps {
  readonly balance: CreditBalanceState | null;
  readonly dailyBurnRate?: number;
  readonly onTopUp?: () => void;
  readonly className?: string;
}

/** Credit balance summary with held credits and runway forecast. */
export function CreditBalance({
  balance,
  dailyBurnRate = 0,
  onTopUp,
  className,
}: CreditBalanceProps) {
  const available = Number.parseFloat(balance?.available ?? "0") || 0;
  const held = Number.parseFloat(balance?.held ?? "0") || 0;
  const forecastDays =
    dailyBurnRate > 0 ? Math.max(0, Math.floor(available / dailyBurnRate)) : null;

  return (
    <section
      aria-label="Credit Balance"
      className={clsx("rounded-xl border border-border bg-surface p-5", className)}
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-xs font-medium text-text-muted">
            <Coins className="h-4 w-4 text-primary" aria-hidden="true" />
            <span>Available Credits</span>
          </div>
          <p
            data-testid="credit-available-value"
            className="font-mono text-3xl font-bold text-text"
          >
            {balance?.available ?? "0"}
          </p>
        </div>

        {onTopUp && (
          <Button variant="primary" size="sm" onClick={onTopUp}>
            Top Up Credits
          </Button>
        )}
      </div>

      <div className="mt-4 grid gap-3 border-t border-border pt-4 text-xs sm:grid-cols-2">
        <div className="flex items-center gap-2 text-text-muted">
          <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            Held for active tasks:{" "}
            <strong className="font-mono text-text">{held.toFixed(2)}</strong>
          </span>
        </div>

        <div className="flex items-center gap-2 text-text-muted">
          <TrendingDown className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>
            {forecastDays !== null
              ? `Estimated runway: ~${forecastDays} days`
              : "Estimated runway: steady"}
          </span>
        </div>
      </div>
    </section>
  );
}
