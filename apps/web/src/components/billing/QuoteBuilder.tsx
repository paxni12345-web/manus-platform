"use client";

import React, { useState } from "react";

export interface QuoteItemDraft {
  readonly sku: string;
  readonly description: string;
  readonly qty: number;
  readonly unitPrice: number;
  readonly discountPct: number;
}

export interface QuoteBuilderProps {
  readonly onCreateQuote?: (items: readonly QuoteItemDraft[], total: number) => void;
}

/** Interactive enterprise sales quote builder calculating line totals and discounts. */
export function QuoteBuilder({ onCreateQuote }: QuoteBuilderProps) {
  const [items, setItems] = useState<QuoteItemDraft[]>([
    { sku: "ENT-SEAT", description: "Enterprise Seat", qty: 25, unitPrice: 49, discountPct: 10 },
  ]);

  const total = items.reduce((acc, item) => {
    const net = item.qty * item.unitPrice * (1 - item.discountPct / 100);
    return acc + net;
  }, 0);

  const addItem = () => {
    setItems((prev) => [
      ...prev,
      { sku: "ADDON-DEDICATED", description: "Dedicated Pool", qty: 1, unitPrice: 500, discountPct: 0 },
    ]);
  };

  return (
    <section className="space-y-4 rounded-lg border border-border bg-surface p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-semibold text-text">Enterprise Quote Builder</h2>
        <button
          type="button"
          onClick={addItem}
          className="rounded border border-border px-2.5 py-1 text-xs font-medium text-text"
        >
          + Add Line Item
        </button>
      </div>
      <div className="space-y-2">
        {items.map((item, idx) => (
          <div
            key={`${item.sku}-${idx}`}
            className="grid grid-cols-4 gap-2 rounded border border-border bg-bg p-2 text-xs"
          >
            <span className="font-mono font-medium text-text">{item.sku}</span>
            <span className="text-text-muted">{item.description}</span>
            <span className="text-text">
              {item.qty} × ${item.unitPrice}
            </span>
            <span className="text-right font-medium text-text">-{item.discountPct}%</span>
          </div>
        ))}
      </div>
      <div className="flex items-center justify-between border-t border-border pt-3">
        <span className="text-sm font-semibold text-text">Total: ${total.toFixed(2)}</span>
        <button
          type="button"
          onClick={() => onCreateQuote?.(items, total)}
          className="rounded bg-accent px-3 py-1.5 text-sm font-medium text-white"
        >
          Generate Quote
        </button>
      </div>
    </section>
  );
}
