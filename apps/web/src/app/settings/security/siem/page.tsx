"use client";

import React, { useState } from "react";
import { apiClient } from "@/lib/api-client";

/** Organization SIEM streaming configuration page (write-only secret). */
export default function SiemSettingsPage() {
  const [orgId] = useState("org-1");
  const [siemType, setSiemType] = useState("splunk_hec");
  const [endpoint, setEndpoint] = useState("");
  const [secret, setSecret] = useState("");
  const [status, setStatus] = useState<string | null>(null);

  const handleSave = async () => {
    await apiClient.request(`/v1/orgs/${orgId}/siem`, {
      method: "PUT",
      body: { siem_type: siemType, endpoint, secret, enabled: true },
    });
    setSecret("");
    setStatus("SIEM destination saved (secret stored securely).");
  };

  const handleTest = async () => {
    const res = await apiClient.request<{ ok: boolean }>(`/v1/orgs/${orgId}/siem/test`, {
      method: "POST",
    });
    setStatus(res.ok ? "SIEM connectivity test succeeded." : "No active SIEM destination.");
  };

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <h1 className="text-2xl font-semibold text-text">SIEM Audit Streaming</h1>
      {status && <p className="text-xs text-success">{status}</p>}
      <section className="space-y-3 rounded-lg border border-border bg-surface p-5">
        <select
          aria-label="SIEM Provider"
          value={siemType}
          onChange={(e) => setSiemType(e.target.value)}
          className="rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
        >
          <option value="splunk_hec">Splunk HEC</option>
          <option value="datadog">Datadog Logs</option>
          <option value="elastic">Elastic Security</option>
          <option value="sentinel">Microsoft Sentinel</option>
          <option value="s3_syslog">S3 / Syslog</option>
        </select>
        <input
          type="url"
          value={endpoint}
          onChange={(e) => setEndpoint(e.target.value)}
          placeholder="https://siem.example.com/services/collector"
          className="w-full rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
        />
        <input
          type="password"
          value={secret}
          onChange={(e) => setSecret(e.target.value)}
          placeholder="Write-only HEC / API token"
          className="w-full rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
        />
        <div className="flex gap-3">
          <button
            type="button"
            onClick={() => void handleSave()}
            className="rounded bg-accent px-3 py-1.5 text-sm font-medium text-white"
          >
            Save SIEM Destination
          </button>
          <button
            type="button"
            onClick={() => void handleTest()}
            className="rounded border border-border px-3 py-1.5 text-sm text-text"
          >
            Send Test Event
          </button>
        </div>
      </section>
    </main>
  );
}
