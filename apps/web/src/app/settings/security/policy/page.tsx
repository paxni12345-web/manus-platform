/**
 * Organization security policy settings page: editor, impact simulator, and version history.
 *
 * Purpose: Let org admins author policies, preview rule outcomes safely, and roll back versions.
 * Constraints: Zero `any`, uses typed fetch wrapper, < 200 LOC.
 */

"use client";

import { useCallback, useEffect, useState } from "react";

import { PolicyEditor } from "@/components/security/PolicyEditor";
import { TaintExplainer, type DataOrigin } from "@/components/security/TaintExplainer";
import { apiClient } from "@/lib/api-client";

interface PolicyVersionRecord {
  readonly id: string;
  readonly version: number;
  readonly source: string;
  readonly status: string;
  readonly created_at: string;
}

interface PolicyGetResponse {
  readonly active: PolicyVersionRecord | null;
  readonly versions: readonly PolicyVersionRecord[];
}

interface SimulationDecision {
  readonly action: "allow" | "ask" | "deny";
  readonly matched_rules: readonly string[];
  readonly reason: string;
  readonly explanation_user: string;
  readonly taint_sources: readonly DataOrigin[];
}

const DEFAULT_POLICY_SOURCE = [
  "# Organization security policy",
  "deny tool shell_exec when tainted",
  "ask tool send_email when tainted",
].join("\n");

/** Security policy management page for organization administrators. */
export default function SecurityPolicyPage() {
  const [orgId] = useState("org-1");
  const [source, setSource] = useState(DEFAULT_POLICY_SOURCE);
  const [versions, setVersions] = useState<readonly PolicyVersionRecord[]>([]);
  const [saving, setSaving] = useState(false);
  const [simTool, setSimTool] = useState("send_email");
  const [simOrigin, setSimOrigin] = useState<DataOrigin>("untrusted_web");
  const [simResult, setSimResult] = useState<SimulationDecision | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadPolicy = useCallback(async () => {
    try {
      const data = await apiClient.request<PolicyGetResponse>(
        `/v1/orgs/${orgId}/security/policy`
      );
      setVersions(data.versions);
      if (data.active?.source) {
        setSource(data.active.source);
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load security policy.");
    }
  }, [orgId]);

  useEffect(() => {
    void loadPolicy();
  }, [loadPolicy]);

  const handlePublish = async () => {
    setSaving(true);
    setError(null);
    try {
      await apiClient.request<PolicyVersionRecord>(`/v1/orgs/${orgId}/security/policy`, {
        method: "PUT",
        body: { source, status: "active" },
      });
      await loadPolicy();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish policy.");
    } finally {
      setSaving(false);
    }
  };

  const handleRollback = async (targetVersion: number) => {
    setSaving(true);
    setError(null);
    try {
      await apiClient.request<PolicyVersionRecord>(`/v1/orgs/${orgId}/security/policy`, {
        method: "PUT",
        body: { rollback_version: targetVersion },
      });
      await loadPolicy();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to roll back policy.");
    } finally {
      setSaving(false);
    }
  };

  const handleSimulate = async () => {
    setError(null);
    try {
      const decision = await apiClient.request<SimulationDecision>(
        `/v1/orgs/${orgId}/security/policies/simulate`,
        {
          method: "POST",
          body: {
            tool_name: simTool,
            taint_sources: [simOrigin],
            source,
          },
        }
      );
      setSimResult(decision);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed.");
    }
  };

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Security Policy</h1>
        <p className="text-sm text-text-muted">
          Write rules, preview how actions are checked, and restore earlier versions.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
          {error}
        </div>
      )}

      <PolicyEditor value={source} onChange={setSource} onSave={() => void handlePublish()} saving={saving} />

      <section className="space-y-4 rounded-lg border border-border bg-surface p-5">
        <h2 className="text-base font-semibold text-text">Impact Simulator</h2>
        <div className="flex flex-wrap items-end gap-3">
          <label className="space-y-1 text-xs text-text-muted">
            <span>Action / tool</span>
            <input
              type="text"
              value={simTool}
              onChange={(e) => setSimTool(e.target.value)}
              className="block rounded-md border border-border bg-bg px-3 py-1.5 text-sm text-text"
            />
          </label>
          <label className="space-y-1 text-xs text-text-muted">
            <span>Data origin</span>
            <select
              value={simOrigin}
              onChange={(e) => setSimOrigin(e.target.value)}
              className="block rounded-md border border-border bg-bg px-3 py-1.5 text-sm text-text"
            >
              <option value="untrusted_web">Website visited</option>
              <option value="untrusted_file">Uploaded file</option>
              <option value="untrusted_tool">Connected app</option>
              <option value="secret">Private account details</option>
              <option value="trusted_user">Direct user message</option>
            </select>
          </label>
          <button
            type="button"
            onClick={() => void handleSimulate()}
            className="rounded-md border border-border bg-bg px-3 py-1.5 text-sm font-medium text-text hover:bg-surface"
          >
            Test impact
          </button>
        </div>

        {simResult && (
          <div className="space-y-3">
            <div className="text-sm text-text">
              Outcome: <strong className="uppercase">{simResult.action}</strong> — {simResult.reason}
            </div>
            {simResult.action === "ask" && (
              <TaintExplainer
                sources={simResult.taint_sources}
                actionLabel={simTool}
                reason={simResult.explanation_user}
              />
            )}
          </div>
        )}
      </section>

      <section className="space-y-3 rounded-lg border border-border bg-surface p-5">
        <h2 className="text-base font-semibold text-text">Version History</h2>
        {versions.length === 0 ? (
          <p className="text-sm text-text-muted">No published policy versions yet.</p>
        ) : (
          <ul className="space-y-2">
            {versions.map((ver) => (
              <li
                key={ver.id}
                className="flex items-center justify-between rounded-md border border-border bg-bg px-3 py-2 text-sm"
              >
                <div>
                  <span className="font-medium text-text">Version {ver.version}</span>
                  <span className="ml-2 text-xs text-text-muted">({ver.status})</span>
                </div>
                {ver.status !== "active" && (
                  <button
                    type="button"
                    disabled={saving}
                    onClick={() => void handleRollback(ver.version)}
                    className="rounded-md border border-border px-2.5 py-1 text-xs font-medium text-text hover:bg-surface"
                  >
                    Restore
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
