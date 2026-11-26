"use client";

import React, { useMemo, useState } from "react";

export interface SubmissionQueueItem {
  readonly id: string;
  readonly listingTitle: string;
  readonly submitterId: string;
  readonly version: string;
  readonly status: "pending_review" | "approved" | "rejected";
}

export interface MarketplaceReviewQueueProps {
  readonly currentReviewerId?: string;
  readonly initialItems?: readonly SubmissionQueueItem[];
}

const DEFAULT_QUEUE: readonly SubmissionQueueItem[] = [
  {
    id: "sub-1",
    listingTitle: "SQL Analyzer",
    submitterId: "creator-99",
    version: "1.0.0",
    status: "pending_review",
  },
];

/** Admin submission review queue; excludes the current reviewer's own submissions. */
export default function MarketplaceReviewPage({
  currentReviewerId = "staff-1",
  initialItems = DEFAULT_QUEUE,
}: MarketplaceReviewQueueProps) {
  const [items, setItems] = useState<readonly SubmissionQueueItem[]>(initialItems);

  const visibleQueue = useMemo(
    () => items.filter((item) => item.submitterId !== currentReviewerId),
    [items, currentReviewerId],
  );

  const decide = (id: string, status: "approved" | "rejected") => {
    setItems((prev) =>
      prev.map((item) => (item.id === id ? { ...item, status } : item)),
    );
  };

  return (
    <main className="space-y-4 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Marketplace Review Queue</h1>
        <p className="text-xs text-text-muted">
          Own submissions are hidden to enforce separation of duties.
        </p>
      </header>

      {visibleQueue.length === 0 ? (
        <p className="text-sm text-text-muted">No eligible submissions awaiting review.</p>
      ) : (
        <ul className="space-y-2">
          {visibleQueue.map((item) => (
            <li
              key={item.id}
              className="flex items-center justify-between rounded border border-border bg-surface p-3 text-sm"
            >
              <div>
                <p className="font-medium text-text">
                  {item.listingTitle} (v{item.version})
                </p>
                <p className="text-xs text-text-muted">
                  Submitter: {item.submitterId} · {item.status}
                </p>
              </div>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => decide(item.id, "approved")}
                  className="rounded bg-accent px-2.5 py-1 text-xs font-medium text-white"
                >
                  Approve
                </button>
                <button
                  type="button"
                  onClick={() => decide(item.id, "rejected")}
                  className="rounded border border-border px-2.5 py-1 text-xs font-medium text-text"
                >
                  Reject
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
