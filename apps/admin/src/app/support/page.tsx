"use client";

import React from "react";
import Link from "next/link";

interface SupportCaseSummary {
  readonly id: string;
  readonly subject: string;
  readonly severity: "low" | "medium" | "high" | "critical";
  readonly state: string;
}

const CASES: readonly SupportCaseSummary[] = [
  { id: "case-101", subject: "Sandbox timeout on PDF export", severity: "high", state: "open" },
  { id: "case-102", subject: "Invoice VAT ID update", severity: "low", state: "investigating" },
];

/** Admin support ticket queue page. */
export default function AdminSupportListPage() {
  return (
    <main className="space-y-4 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Support Cases</h1>
        <p className="text-xs text-text-muted">
          Internal MFA-gated customer support queue.
        </p>
      </header>
      <ul className="space-y-2">
        {CASES.map((c) => (
          <li
            key={c.id}
            className="flex items-center justify-between rounded border border-border bg-surface p-3 text-sm"
          >
            <Link href={`/support/${c.id}`} className="font-medium text-text hover:underline">
              {c.subject}
            </Link>
            <span className="text-xs uppercase text-text-muted">
              {c.severity} · {c.state}
            </span>
          </li>
        ))}
      </ul>
    </main>
  );
}
