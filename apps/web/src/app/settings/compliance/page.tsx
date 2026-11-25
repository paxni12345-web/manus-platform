"use client";

import React, { useEffect, useState } from "react";

import { ControlTable, type ComplianceControlRow } from "@/components/security/ControlTable";
import { apiClient } from "@/lib/api-client";

/** Organization compliance control posture and temporary auditor link generator. */
export default function ComplianceOverviewPage() {
  const [orgId] = useState("org-1");
  const [controls, setControls] = useState<ComplianceControlRow[]>([]);
  const [auditorUrl, setAuditorUrl] = useState<string | null>(null);

  useEffect(() => {
    void apiClient
      .request<{ items: ComplianceControlRow[] }>(
        `/v1/orgs/${orgId}/compliance/controls`
      )
      .then((res) => setControls(res.items))
      .catch(() => setControls([]));
  }, [orgId]);

  const handleIssueLink = async () => {
    const res = await apiClient.request<{ url: string }>(
      `/v1/orgs/${orgId}/compliance/auditor-links`,
      { method: "POST", body: { ttl_hours: 72 } }
    );
    setAuditorUrl(res.url);
  };

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-text">Compliance & Evidence</h1>
          <p className="text-sm text-text-muted">
            Automated SOC 2 and ISO 27001 control monitoring.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void handleIssueLink()}
          className="rounded bg-accent px-3 py-1.5 text-sm font-medium text-white"
        >
          Issue 72h Auditor Link
        </button>
      </div>
      {auditorUrl && (
        <div className="rounded border border-border bg-surface p-3 text-xs text-text">
          Temporary Auditor Portal: <code className="font-mono">{auditorUrl}</code>
        </div>
      )}
      <ControlTable controls={controls} />
    </main>
  );
}
