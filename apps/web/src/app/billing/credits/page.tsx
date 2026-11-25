/**
 * Credits and ledger page: balance summary, top-up dialog, usage breakdown, and ledger history.
 *
 * Purpose: Display credit balance, ledger transactions, and Stripe Checkout top-up flow.
 * Constraints: Zero `any`, <= 130 LOC.
 */

"use client";

import { useState } from "react";

import { CreditBalance } from "@/components/billing/CreditBalance";
import { TopUpDialog } from "@/components/billing/TopUpDialog";
import { UsageBreakdown, type UsageBreakdownItem } from "@/components/billing/UsageBreakdown";
import { useBilling } from "@/hooks/use-billing";

const DEFAULT_BREAKDOWN: readonly UsageBreakdownItem[] = [];

/** Credits balance, ledger, and top-up page (`/billing/credits`). */
export default function BillingCreditsPage() {
  const { credits, ledger, startTopUp, isMutating, error } = useBilling();
  const [dialogOpen, setDialogOpen] = useState(false);

  const handleConfirmTopUp = async (amount: string) => {
    const res = await startTopUp(amount);
    setDialogOpen(false);
    if (res.url) {
      window.location.assign(res.url);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold text-text">Credits &amp; Ledger</h1>
        <p className="text-sm text-text-muted">
          Track available credits, active task holds, and append-only ledger history.
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {error.message}
        </div>
      )}

      <CreditBalance balance={credits} onTopUp={() => setDialogOpen(true)} />

      <UsageBreakdown items={DEFAULT_BREAKDOWN} />

      <section aria-label="Credit Ledger" className="rounded-xl border border-border bg-surface p-5">
        <h2 className="mb-3 text-sm font-semibold text-text">Ledger History</h2>
        {ledger.length === 0 ? (
          <p className="text-xs text-text-muted">No ledger entries recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border text-text-muted">
                  <th scope="col" className="py-2 pr-3 font-medium">
                    Kind
                  </th>
                  <th scope="col" className="py-2 pr-3 font-medium">
                    Amount
                  </th>
                  <th scope="col" className="py-2 pr-3 font-medium">
                    Reference
                  </th>
                  <th scope="col" className="py-2 text-right font-medium">
                    Created
                  </th>
                </tr>
              </thead>
              <tbody>
                {ledger.map((entry) => (
                  <tr key={entry.id} className="border-b border-border/60 last:border-b-0">
                    <td className="py-2 pr-3 font-medium capitalize text-text">{entry.kind}</td>
                    <td className="py-2 pr-3 font-mono text-text">{entry.amount}</td>
                    <td className="py-2 pr-3 font-mono text-text-muted">{entry.ref || "-"}</td>
                    <td className="py-2 text-right text-text-muted">{entry.created_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <TopUpDialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        onConfirm={handleConfirmTopUp}
        loading={isMutating}
      />
    </div>
  );
}
