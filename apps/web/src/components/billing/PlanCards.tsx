/**
 * Subscription plan comparison cards highlighting the active plan and upgrade actions.
 *
 * Purpose: Render Free / Pro / Team plan tiers with monthly credits, price, and features.
 * Constraints: Zero `any`, accessible current-plan indicator, <= 130 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Check } from "lucide-react";

import { Button } from "@/components/ui/Button";
import type { BillingPlan } from "@/hooks/use-billing";

export interface PlanCardsProps {
  readonly plans: readonly BillingPlan[];
  readonly currentPlanId: string;
  readonly loading?: boolean;
  readonly onSelectPlan?: (planId: string) => void;
  readonly className?: string;
}

/** Plan comparison grid with active plan highlight and upgrade/current buttons. */
export function PlanCards({
  plans,
  currentPlanId,
  loading = false,
  onSelectPlan,
  className,
}: PlanCardsProps) {
  return (
    <div className={clsx("grid gap-4 md:grid-cols-3", className)}>
      {plans.map((plan) => {
        const isCurrent = plan.id === currentPlanId;
        return (
          <section
            key={plan.id}
            data-testid={`plan-card-${plan.id}`}
            data-current={isCurrent ? "true" : "false"}
            aria-label={plan.name}
            className={clsx(
              "flex flex-col justify-between rounded-xl border p-5 transition-colors",
              isCurrent
                ? "border-primary bg-primary/5 ring-2 ring-primary/30"
                : "border-border bg-surface",
            )}
          >
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-lg font-semibold text-text">{plan.name}</h2>
                {isCurrent && (
                  <span className="rounded-full bg-primary px-2.5 py-0.5 text-xs font-semibold text-white">
                    Current Plan
                  </span>
                )}
              </div>

              <div className="flex items-baseline gap-1">
                <span className="font-mono text-2xl font-bold text-text">
                  ${plan.monthly_price_usd}
                </span>
                <span className="text-xs text-text-muted">/mo</span>
              </div>

              <p className="text-xs font-medium text-text-muted">
                {plan.monthly_credits} credits / month
              </p>

              <ul className="space-y-1.5 pt-2 text-xs text-text">
                {plan.features.map((feat) => (
                  <li key={feat} className="flex items-center gap-2">
                    <Check className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
                    <span>{feat}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="pt-5">
              <Button
                variant={isCurrent ? "secondary" : "primary"}
                size="sm"
                className="w-full"
                disabled={isCurrent || loading}
                onClick={() => onSelectPlan?.(plan.id)}
              >
                {isCurrent ? "Active Plan" : `Switch to ${plan.name}`}
              </Button>
            </div>
          </section>
        );
      })}
    </div>
  );
}
