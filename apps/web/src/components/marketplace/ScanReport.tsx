"use client";

import React from "react";

export interface ScanReportProps {
  readonly status: "pending_scan" | "scan_failed" | "pending_review" | "approved" | "rejected";
  readonly findings: readonly string[];
}

/** Automated security scan report shown to creators during submission. */
export function ScanReport({ status, findings }: ScanReportProps) {
  const passed = status === "pending_review" || status === "approved";
  return (
    <section className="rounded-lg border border-border bg-surface p-4 text-sm">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-text">Automated Security Scan</h3>
        <span className="rounded bg-bg px-2 py-0.5 text-xs font-medium uppercase text-text-muted">
          {status}
        </span>
      </div>
      {findings.length === 0 ? (
        <p className="mt-2 text-xs text-text-muted">
          {passed ? "All static security checks passed." : "Scan queued or awaiting results."}
        </p>
      ) : (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-red-600">
          {findings.map((finding) => (
            <li key={finding}>{finding}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
