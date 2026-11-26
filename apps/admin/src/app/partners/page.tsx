"use client";

import React from "react";

interface PartnerRow {
  readonly id: string;
  readonly name: string;
  readonly tier: string;
  readonly managedOrgs: number;
  readonly status: "onboarding" | "active" | "suspended";
}

const PARTNERS: readonly PartnerRow[] = [
  { id: "p-1", name: "Siam Cloud Resellers", tier: "gold", managedOrgs: 14, status: "active" },
  { id: "p-2", name: "APAC Digital", tier: "silver", managedOrgs: 3, status: "onboarding" },
];

/** Admin console page for managing authorized reseller partners and tiers. */
export default function AdminPartnersPage() {
  return (
    <main className="space-y-4 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Partner Management</h1>
        <p className="text-xs text-text-muted">
          Review partner onboarding, commission tiers, and managed organization counts.
        </p>
      </header>
      <ul className="space-y-2">
        {PARTNERS.map((p) => (
          <li
            key={p.id}
            className="flex items-center justify-between rounded border border-border bg-surface p-3 text-sm"
          >
            <div>
              <p className="font-medium text-text">{p.name}</p>
              <p className="text-xs text-text-muted">
                Tier: {p.tier} · {p.managedOrgs} orgs
              </p>
            </div>
            <span className="text-xs uppercase text-text-muted">{p.status}</span>
          </li>
        ))}
      </ul>
    </main>
  );
}
