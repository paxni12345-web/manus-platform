/**
 * Billing invoices page displaying historical Stripe invoices and receipt download links.
 *
 * Purpose: Render customer invoice history at `/billing/invoices`.
 * Constraints: Zero `any`, <= 70 LOC.
 */

"use client";

import { useQuery } from "@tanstack/react-query";

import { InvoiceTable } from "@/components/billing/InvoiceTable";
import { BILLING_KEYS, type InvoiceItem } from "@/hooks/use-billing";
import { apiClient } from "@/lib/api-client";

/** Customer invoices route (`/billing/invoices`). */
export default function BillingInvoicesPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: BILLING_KEYS.invoices,
    queryFn: () => apiClient.request<{ invoices: InvoiceItem[] }>("/v1/billing/invoices"),
  });

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-6 sm:px-6">
      <div>
        <h1 className="text-2xl font-semibold text-text">Invoices</h1>
        <p className="text-sm text-text-muted">Download receipts and check payment statuses.</p>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-danger"
        >
          {error instanceof Error ? error.message : "Failed to load invoices."}
        </div>
      )}

      {isLoading ? (
        <p className="text-sm text-text-muted">Loading invoices...</p>
      ) : (
        <InvoiceTable invoices={data?.invoices ?? []} />
      )}
    </div>
  );
}
