"use client";

import React, { useState } from "react";

interface AbuseEntry {
  readonly id: string;
  readonly target: string;
  readonly reason: string;
  readonly banned: boolean;
}

/** Admin trust & safety abuse queue and ban list management page. */
export default function AdminAbusePage() {
  const [entries, setEntries] = useState<AbuseEntry[]>([
    { id: "ab-1", target: "listing:spam-bot", reason: "Unverified review burst", banned: false },
  ]);

  const toggleBan = (id: string) => {
    setEntries((prev) =>
      prev.map((item) => (item.id === id ? { ...item, banned: !item.banned } : item)),
    );
  };

  return (
    <main className="space-y-4 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Abuse Queue & Ban List</h1>
        <p className="text-xs text-text-muted">
          Review flagged listings, review spam, and enforce account bans.
        </p>
      </header>
      <ul className="space-y-2">
        {entries.map((entry) => (
          <li
            key={entry.id}
            className="flex items-center justify-between rounded border border-border bg-surface p-3 text-sm"
          >
            <div>
              <p className="font-medium text-text">{entry.target}</p>
              <p className="text-xs text-text-muted">{entry.reason}</p>
            </div>
            <button
              type="button"
              onClick={() => toggleBan(entry.id)}
              className="rounded border border-border px-3 py-1 text-xs font-medium text-text"
            >
              {entry.banned ? "Unban" : "Ban"}
            </button>
          </li>
        ))}
      </ul>
    </main>
  );
}
