/**
 * Customer invoice history table with status badges and PDF download links.
 *
 * Purpose: Display billing invoices for /billing/invoices.
 * Constraints: Zero `any`, accessible table markup, <= 110 LOC.
 */

"use client";

import { clsx } from "clsx";
import { FileText } from "lucide-react";

import type { InvoiceItem } from "@/hooks/use-billing";

export interface InvoiceTableProps {
  readonly invoices: readonly InvoiceItem[];
  readonly className?: string;
}

const STATUS_CLASS: Readonly<Record<InvoiceItem["status"], string>> = {
  paid: "bg-emerald-500/10 text-emerald-600 border-emerald-500/30",
  pending: "bg-warning/10 text-warning border-warning/30",
  failed: "bg-danger/10 text-danger border-danger/30",
  refunded: "bg-surface-elevated text-text-muted border-border",
  void: "bg-surface-elevated text-text-muted border-border",
};

/** Accessible table rendering billing invoices and payment statuses. */
export function InvoiceTable({ invoices, className }: InvoiceTableProps) {
  if (invoices.length === 0) {
    return (
      <div
        className={clsx(
          "rounded-lg border border-border bg-surface p-6 text-center text-sm text-text-muted",
          className,
        )}
      >
        No invoices yet.
      </div>
    );
  }

  return (
    <div className={clsx("overflow-x-auto rounded-lg border border-border bg-surface", className)}>
      <table className="w-full border-collapse text-left text-xs">
        <thead>
          <tr className="border-b border-border text-text-muted">
            <th scope="col" className="px-4 py-3 font-medium">
              Period
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Invoice ID
            </th>
            <th scope="col" className="px-4 py-3 font-medium">
              Status
            </th>
            <th scope="col" className="px-4 py-3 text-right font-medium">
              Amount
            </th>
            <th scope="col" className="px-4 py-3 text-right font-medium">
              Receipt
            </th>
          </tr>
        </thead>
        <tbody>
          {invoices.map((inv) => (
            <tr key={inv.id} className="border-b border-border/60 last:border-b-0">
              <td className="px-4 py-3 font-medium text-text">{inv.period}</td>
              <td className="px-4 py-3 font-mono text-text-muted">{inv.stripe_id}</td>
              <td className="px-4 py-3">
                <span
                  className={clsx(
                    "inline-block rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize",
                    STATUS_CLASS[inv.status],
                  )}
                >
                  {inv.status}
                </span>
              </td>
              <td className="px-4 py-3 text-right font-mono text-text">
                {inv.amount} {inv.currency.toUpperCase()}
              </td>
              <td className="px-4 py-3 text-right">
                {inv.pdf_key ? (
                  <a
                    href={`/v1/files/${inv.pdf_key}`}
                    className="inline-flex items-center gap-1 text-primary hover:underline"
                  >
                    <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>PDF</span>
                  </a>
                ) : (
                  <span className="text-text-muted">-</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
