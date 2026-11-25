"use client";

import React, { useState } from "react";

interface LegalHoldSummary {
  readonly hold_id: string;
  readonly org_id: string;
  readonly reason: string;
  readonly active: boolean;
}

/** Internal legal-team console for legal holds and eDiscovery (not customer-facing). */
export default function AdminLegalPage() {
  const [orgId, setOrgId] = useState("org-1");
  const [reason, setReason] = useState("");
  const [holds, setHolds] = useState<LegalHoldSummary[]>([]);

  const handleCreate = () => {
    if (!reason.trim()) return;
    setHolds((prev) => [
      { hold_id: `hold-${prev.length + 1}`, org_id: orgId, reason, active: true },
      ...prev,
    ]);
    setReason("");
  };

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Legal Holds & eDiscovery</h1>
        <p className="text-xs text-text-muted">
          Internal legal team console. All queries and exports are immutably audited.
        </p>
      </header>

      <section className="flex flex-wrap gap-3 rounded border border-border bg-surface p-4">
        <input
          type="text"
          value={orgId}
          onChange={(e) => setOrgId(e.target.value)}
          placeholder="Organization ID"
          className="rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
        />
        <input
          type="text"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder="Legal hold matter / reason"
          className="flex-1 rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
        />
        <button
          type="button"
          onClick={handleCreate}
          className="rounded bg-accent px-3 py-1.5 text-sm font-medium text-white"
        >
          Place Legal Hold
        </button>
      </section>

      <ul className="space-y-2">
        {holds.map((h) => (
          <li
            key={h.hold_id}
            className="flex items-center justify-between rounded border border-border bg-surface p-3 text-sm"
          >
            <div>
              <strong>{h.org_id}</strong> — {h.reason}
            </div>
            <span className="text-xs uppercase">{h.active ? "Active" : "Released"}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
