"use client";

import React from "react";

export interface ConsentStatusProps {
  readonly datasetId: string;
  readonly activeCount: number;
  readonly revokedCount: number;
  readonly deletedCount: number;
  readonly slaCompliant: boolean;
}

/** Displays dataset consent lineage, revocation purges, and SLA compliance. */
export function ConsentStatus({
  datasetId,
  activeCount,
  revokedCount,
  deletedCount,
  slaCompliant,
}: ConsentStatusProps) {
  return (
    <div className="flex items-center justify-between rounded border border-border bg-surface p-3 text-xs">
      <div className="space-y-0.5">
        <p className="font-medium text-text">Consent &amp; Deletion ({datasetId})</p>
        <p className="text-text-muted">
          Active: {activeCount} · Revoked: {revokedCount} · Purged: {deletedCount}
        </p>
      </div>
      <span
        className={`rounded px-2 py-0.5 font-medium ${
          slaCompliant
            ? "bg-emerald-500/10 text-emerald-600"
            : "bg-red-500/10 text-red-600"
        }`}
      >
        {slaCompliant ? "Within SLA" : "SLA Breach"}
      </span>
    </div>
  );
}
