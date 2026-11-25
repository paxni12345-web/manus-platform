"use client";

import React, { useState } from "react";
import { apiClient } from "@/lib/api-client";

interface IpAllowlistResponse {
  readonly cidrs: string[];
  readonly self_lockout_warning: string | null;
  readonly recovery_token: string | null;
}

/** Organization session lifetime and IP allowlist configuration page. */
export default function SessionPoliciesPage() {
  const [orgId] = useState("org-1");
  const [maxAge, setMaxAge] = useState(480);
  const [idleTimeout, setIdleTimeout] = useState(60);
  const [cidrsText, setCidrsText] = useState("");
  const [warning, setWarning] = useState<string | null>(null);
  const [recoveryToken, setRecoveryToken] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);

  const saveSessionPolicy = async () => {
    await apiClient.request(`/v1/orgs/${orgId}/session-policy`, {
      method: "PUT",
      body: { max_age_minutes: maxAge, idle_timeout_minutes: idleTimeout },
    });
    setStatus("Session policy saved.");
  };

  const saveAllowlist = async () => {
    const cidrs = cidrsText
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const res = await apiClient.request<IpAllowlistResponse>(
      `/v1/orgs/${orgId}/ip-allowlist`,
      { method: "PUT", body: { cidrs, recovery_bypass_enabled: true } }
    );
    setWarning(res.self_lockout_warning);
    setRecoveryToken(res.recovery_token);
    setStatus("IP allowlist updated.");
  };

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <h1 className="text-2xl font-semibold text-text">Session & IP Policies</h1>

      {warning && (
        <div role="alert" className="rounded border border-warning/40 bg-warning/10 p-3 text-sm text-warning">
          {warning} {recoveryToken ? `Recovery token: ${recoveryToken}` : ""}
        </div>
      )}
      {status && <p className="text-xs text-success">{status}</p>}

      <section className="space-y-3 rounded-lg border border-border bg-surface p-5">
        <h2 className="text-base font-semibold text-text">Session Timeouts</h2>
        <div className="flex gap-4">
          <label className="text-xs text-text-muted">
            Max age (minutes)
            <input
              type="number"
              value={maxAge}
              onChange={(e) => setMaxAge(Number(e.target.value))}
              className="mt-1 block rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
            />
          </label>
          <label className="text-xs text-text-muted">
            Idle timeout (minutes)
            <input
              type="number"
              value={idleTimeout}
              onChange={(e) => setIdleTimeout(Number(e.target.value))}
              className="mt-1 block rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
            />
          </label>
        </div>
        <button
          type="button"
          onClick={() => void saveSessionPolicy()}
          className="rounded bg-accent px-3 py-1.5 text-sm font-medium text-white"
        >
          Save Session Policy
        </button>
      </section>

      <section className="space-y-3 rounded-lg border border-border bg-surface p-5">
        <h2 className="text-base font-semibold text-text">IP Allowlist (CIDR)</h2>
        <input
          type="text"
          value={cidrsText}
          onChange={(e) => setCidrsText(e.target.value)}
          placeholder="203.0.113.0/24, 198.51.100.0/24"
          className="w-full rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
        />
        <button
          type="button"
          onClick={() => void saveAllowlist()}
          className="rounded bg-accent px-3 py-1.5 text-sm font-medium text-white"
        >
          Save IP Allowlist
        </button>
      </section>
    </main>
  );
}
