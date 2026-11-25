"use client";

import React, { useCallback, useEffect, useState } from "react";

import { DlpPolicyEditor, type DlpRuleItem, type DlpScanPoint } from "@/components/security/DlpPolicyEditor";
import { DlpTester, type DlpTestResult } from "@/components/security/DlpTester";
import { apiClient } from "@/lib/api-client";

interface DlpPolicyResponse {
  readonly version: number;
  readonly rules: DlpRuleItem[];
}

const DEFAULT_RULES: DlpRuleItem[] = [
  {
    rule_id: "r-thai-nid",
    category: "thai_nid",
    scan_point: "user_prompt",
    action: "redact",
    severity: "high",
    enabled: true,
  },
  {
    rule_id: "r-api-key",
    category: "api_key",
    scan_point: "user_prompt",
    action: "block",
    severity: "critical",
    enabled: true,
  },
];

/** Organization DLP policy configuration and ephemeral text tester page. */
export default function DlpSettingsPage() {
  const [orgId] = useState("org-1");
  const [rules, setRules] = useState<DlpRuleItem[]>(DEFAULT_RULES);
  const [version, setVersion] = useState(1);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadPolicy = useCallback(async () => {
    try {
      const data = await apiClient.request<DlpPolicyResponse>(
        `/v1/orgs/${orgId}/dlp-policy`
      );
      if (data.rules.length > 0) setRules(data.rules);
      setVersion(data.version);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load DLP policy.");
    }
  }, [orgId]);

  useEffect(() => {
    void loadPolicy();
  }, [loadPolicy]);

  const handleSave = async () => {
    setSaving(true);
    setError(null);
    try {
      const saved = await apiClient.request<DlpPolicyResponse>(
        `/v1/orgs/${orgId}/dlp-policy`,
        { method: "PUT", body: { rules, default_action: "warn" } }
      );
      setVersion(saved.version);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save DLP policy.");
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (text: string, scanPoint: DlpScanPoint) =>
    apiClient.request<DlpTestResult>(`/v1/orgs/${orgId}/dlp/test`, {
      method: "POST",
      body: { text, scan_point: scanPoint },
    });

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <header>
        <h1 className="text-2xl font-semibold text-text">Data Loss Prevention (DLP)</h1>
        <p className="text-sm text-text-muted">
          Active policy version: {version}. Protect sensitive PII, Thai NIDs, and secrets.
        </p>
      </header>
      {error && (
        <div role="alert" className="rounded border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
          {error}
        </div>
      )}
      <DlpPolicyEditor rules={rules} onChange={setRules} onSave={() => void handleSave()} saving={saving} />
      <DlpTester onTest={handleTest} />
    </main>
  );
}
