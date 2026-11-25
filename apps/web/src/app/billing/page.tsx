/**
 * Billing overview page: current plan, plan switching, and Stripe Customer Portal management.
 *
 * Purpose: Let users view their active subscription, switch plans, or open Stripe Portal.
 * Constraints: Zero `any`, <= 120 LOC.
 */

"use client";

import Link from "next/link";

import { PlanCards } from "@/components/billing/PlanCards";
import { Button } from "@/components/ui/Button";
import { useBilling } from "@/hooks/use-billing";

/** Main billing and subscription management page (`/billing`). */
export default function BillingPage() {
  const {
    plans,
    subscription,
    isLoading,
    error,
    startCheckout,
    openPortal,
    cancelSubscription,
    isMutating,
  } = useBilling();

  const currentPlanId = subscription?.entitled_plan_id ?? "free";

  const handleSelectPlan = async (planId: string) => {
    const res = await startCheckout({ plan_id: planId });
    if (res.url) {
      window.location.assign(res.url);
    }
  };

  const handleOpenPortal = async () => {
    const res = await openPortal("/billing");
    if (res.url) {
      window.location.assign(res.url);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-text">Billing &amp; Plans</h1>
          <p className="text-sm text-text-muted">
            Current plan: <strong className="capitalize text-text">{currentPlanId}</strong>
            {subscription?.cancel_at_period_end ? " (cancels at period end)" : ""}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/billing/credits"
            className="rounded-md border border-border px-3 py-1.5 text-xs font-medium text-text hover:bg-surface-elevated"
          >
            Credits &amp; Ledger
          </Link>
          <Link
            href="/billing/invoices"
            className="rounded-md border border-border px-3 py-1.5 text-xs font-medium text-text hover:bg-surface-elevated"
          >
            Invoices
          </Link>
          <Button
            variant="outline"
            size="sm"
            loading={isMutating}
            onClick={() => void handleOpenPortal()}
          >
            Manage Billing
          </Button>
          {currentPlanId !== "free" && !subscription?.cancel_at_period_end && (
            <Button
              variant="secondary"
              size="sm"
              loading={isMutating}
              onClick={() => void cancelSubscription()}
            >
              Cancel Plan
            </Button>
          )}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {error.message}
        </div>
      )}

      <PlanCards
        plans={plans}
        currentPlanId={currentPlanId}
        loading={isLoading || isMutating}
        onSelectPlan={(planId) => void handleSelectPlan(planId)}
      />
    </div>
  );
}
