"use client";

import React from "react";

export interface InvoiceRecord {
  readonly id: string;
  readonly number: string;
  readonly period: string;
  readonly totalLabel: string;
  readonly status: "paid" | "open" | "void";
  readonly pdfUrl: string;
}

export interface InvoiceListProps {
  readonly invoices: readonly InvoiceRecord[];
}

/** Displays enterprise billing invoices with PDF download links. */
export function InvoiceList({ invoices }: InvoiceListProps) {
  return (
    <section className="rounded-lg border border-border bg-surface p-4">
      <h2 className="mb-3 text-base font-semibold text-text">Invoices</h2>
      {invoices.length === 0 ? (
        <p className="text-xs text-text-muted">No invoices available.</p>
      ) : (
        <ul className="divide-y divide-border text-sm">
          {invoices.map((inv) => (
            <li key={inv.id} className="flex items-center justify-between py-2.5">
              <div>
                <p className="font-medium text-text">{inv.number}</p>
                <p className="text-xs text-text-muted">
                  {inv.period} · {inv.status}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <span className="font-semibold text-text">{inv.totalLabel}</span>
                <a
                  href={inv.pdfUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded border border-border px-2.5 py-1 text-xs font-medium text-text hover:bg-bg"
                >
                  Download PDF
                </a>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
