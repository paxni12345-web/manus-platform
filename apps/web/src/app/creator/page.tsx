"use client";

import React from "react";
import Link from "next/link";

/** Creator portal dashboard showing owned listings, revenue, and payout status. */
export default function CreatorDashboardPage() {
  return (
    <main className="mx-auto max-w-5xl space-y-6 p-6">
      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-text">Creator Dashboard</h1>
          <p className="text-sm text-text-muted">
            Manage published listings, review statuses, and creator payouts.
          </p>
        </div>
        <Link
          href="/creator/new"
          className="rounded bg-accent px-4 py-2 text-sm font-medium text-white"
        >
          New Submission
        </Link>
      </header>

      <section className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-border bg-surface p-4">
          <p className="text-xs text-text-muted">Published Listings</p>
          <p className="mt-1 text-2xl font-bold text-text">2</p>
        </div>
        <div className="rounded-lg border border-border bg-surface p-4">
          <p className="text-xs text-text-muted">Available Balance</p>
          <p className="mt-1 text-2xl font-bold text-text">$420.00</p>
        </div>
        <div className="rounded-lg border border-border bg-surface p-4">
          <p className="text-xs text-text-muted">Pending Payouts</p>
          <p className="mt-1 text-2xl font-bold text-text">$85.00</p>
        </div>
      </section>
    </main>
  );
}
