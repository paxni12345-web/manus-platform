"use client";

import React, { useState } from "react";

interface TrustCertItem {
  readonly id: string;
  readonly framework: string;
  readonly status: "verified" | "in_progress";
}

/** Internal admin manager for public Trust Center certifications and subprocessors. */
export default function AdminTrustCenterPage() {
  const [certs, setCerts] = useState<TrustCertItem[]>([
    { id: "soc2", framework: "SOC 2 Type II", status: "verified" },
    { id: "iso27001", framework: "ISO/IEC 27001:2022", status: "verified" },
    { id: "pdpa", framework: "Thailand PDPA", status: "verified" },
  ]);
  const [newFramework, setNewFramework] = useState("");

  const addCert = () => {
    if (!newFramework.trim()) return;
    setCerts((prev) => [
      ...prev,
      { id: `cert-${prev.length + 1}`, framework: newFramework.trim(), status: "in_progress" },
    ]);
    setNewFramework("");
  };

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Trust Center Content Manager</h1>
        <p className="text-xs text-text-muted">
          Manage published security certifications, subprocessors, and compliance attestations.
        </p>
      </header>

      <div className="flex gap-2">
        <input
          type="text"
          value={newFramework}
          onChange={(e) => setNewFramework(e.target.value)}
          placeholder="Add framework (e.g. HIPAA, GDPR)"
          className="flex-1 rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
        />
        <button
          type="button"
          onClick={addCert}
          className="rounded bg-accent px-3 py-1.5 text-sm font-medium text-white"
        >
          Add Attestation
        </button>
      </div>

      <ul className="space-y-2">
        {certs.map((c) => (
          <li
            key={c.id}
            className="flex items-center justify-between rounded border border-border bg-surface p-3 text-sm"
          >
            <span className="font-medium text-text">{c.framework}</span>
            <span className="text-xs uppercase text-text-muted">{c.status}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
