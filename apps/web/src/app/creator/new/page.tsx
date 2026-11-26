"use client";

import React, { useState } from "react";
import { ScanReport } from "@/components/marketplace/ScanReport";

/** Creator submission wizard showing bundle steps, automated scan report, and review state. */
export default function CreatorNewSubmissionPage() {
  const [title, setTitle] = useState("");
  const [version, setVersion] = useState("1.0.0");
  const [status, setStatus] = useState<"pending_scan" | "pending_review">("pending_scan");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    setStatus("pending_review");
  };

  return (
    <main className="mx-auto max-w-3xl space-y-6 p-6">
      <header>
        <h1 className="text-2xl font-bold text-text">Submit New Listing</h1>
        <p className="text-sm text-text-muted">
          Upload your bundle manifest for automated security scanning and human review.
        </p>
      </header>

      <form onSubmit={handleSubmit} className="space-y-4 rounded-lg border border-border bg-surface p-4">
        <label className="block space-y-1 text-sm">
          <span className="font-medium text-text">Listing Title</span>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Postgres Schema Inspector"
            className="w-full rounded border border-border bg-bg px-3 py-2 text-sm text-text"
          />
        </label>
        <label className="block space-y-1 text-sm">
          <span className="font-medium text-text">Version</span>
          <input
            type="text"
            value={version}
            onChange={(e) => setVersion(e.target.value)}
            className="w-full rounded border border-border bg-bg px-3 py-2 text-sm text-text"
          />
        </label>
        <button
          type="submit"
          className="rounded bg-accent px-4 py-2 text-sm font-medium text-white"
        >
          Run Scan & Submit
        </button>
      </form>

      <ScanReport status={status} findings={[]} />
    </main>
  );
}
