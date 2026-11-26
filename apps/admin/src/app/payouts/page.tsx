"use client";

import React, { useState } from "react";

export const DUAL_APPROVAL_THRESHOLD_USD = 500;

export interface PayoutQueueItem {
  readonly id: string;
  readonly creatorId: string;
  readonly amountUsd: number;
  readonly approvers: readonly string[];
  readonly status: "pending" | "approved";
}

export interface AdminPayoutsPageProps {
  readonly currentAdminId?: string;
  readonly initialPayouts?: readonly PayoutQueueItem[];
}

const DEFAULT_PAYOUTS: readonly PayoutQueueItem[] = [
  {
    id: "pay-1",
    creatorId: "creator-1",
    amountUsd: 750,
    approvers: ["admin-a"],
    status: "pending",
  },
];

/** Admin creator payout approval page enforcing two-person approval above threshold. */
export default function AdminPayoutsPage({
  currentAdminId = "admin-b",
  initialPayouts = DEFAULT_PAYOUTS,
}: AdminPayoutsPageProps) {
  const [payouts, setPayouts] = useState<readonly PayoutQueueItem[]>(initialPayouts);

  const approve = (id: string) => {
    setPayouts((prev) =>
      prev.map((p) => {
        if (p.id !== id) return p;
        const nextApprovers = p.approvers.includes(currentAdminId)
          ? p.approvers
          : [...p.approvers, currentAdminId];
        const required = p.amountUsd >= DUAL_APPROVAL_THRESHOLD_USD ? 2 : 1;
        const nextStatus = nextApprovers.length >= required ? "approved" : "pending";
        return { ...p, approvers: nextApprovers, status: nextStatus };
      }),
    );
  };

  return (
    <main className="space-y-4 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Creator Payout Approvals</h1>
        <p className="text-xs text-text-muted">
          Payouts of ${DUAL_APPROVAL_THRESHOLD_USD}+ require two distinct approvers.
        </p>
      </header>
      <ul className="space-y-2">
        {payouts.map((p) => {
          const needsTwo = p.amountUsd >= DUAL_APPROVAL_THRESHOLD_USD;
          return (
            <li
              key={p.id}
              className="flex items-center justify-between rounded border border-border bg-surface p-3 text-sm"
            >
              <div>
                <p className="font-medium text-text">
                  {p.creatorId} · ${p.amountUsd.toFixed(2)}
                </p>
                <p className="text-xs text-text-muted">
                  Approvals: {p.approvers.length}/{needsTwo ? 2 : 1} · Status: {p.status}
                </p>
              </div>
              <button
                type="button"
                disabled={p.status === "approved"}
                onClick={() => approve(p.id)}
                className="rounded bg-accent px-3 py-1 text-xs font-medium text-white disabled:opacity-50"
              >
                {p.status === "approved" ? "Approved" : "Approve Payout"}
              </button>
            </li>
          );
        })}
      </ul>
    </main>
  );
}
