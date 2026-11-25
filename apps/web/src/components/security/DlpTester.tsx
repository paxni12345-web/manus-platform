"use client";

import React, { useState } from "react";
import type { DlpAction, DlpScanPoint } from "./DlpPolicyEditor";

export interface DlpTestFinding {
  readonly rule_id: string;
  readonly category: string;
  readonly action: DlpAction;
  readonly redacted_preview: string;
}

export interface DlpTestResult {
  readonly persisted: boolean;
  readonly matched_count: number;
  readonly findings: readonly DlpTestFinding[];
}

interface DlpTesterProps {
  readonly onTest: (text: string, scanPoint: DlpScanPoint) => Promise<DlpTestResult>;
}

/** Ephemeral DLP policy tester; never persists or logs tested sample text. */
export function DlpTester({ onTest }: DlpTesterProps) {
  const [text, setText] = useState("");
  const [scanPoint, setScanPoint] = useState<DlpScanPoint>("user_prompt");
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<DlpTestResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleRun = async () => {
    if (!text.trim()) return;
    setRunning(true);
    setError(null);
    try {
      const res = await onTest(text, scanPoint);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Test evaluation failed.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <section className="space-y-3 rounded-lg border border-border bg-surface p-5">
      <div>
        <h2 className="text-base font-semibold text-text">DLP Policy Tester</h2>
        <p className="text-xs text-text-muted">
          Test sample text in memory. Input is never stored or logged.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <select
          aria-label="Scan point"
          value={scanPoint}
          onChange={(e) => setScanPoint(e.target.value as DlpScanPoint)}
          className="rounded border border-border bg-bg px-2.5 py-1.5 text-sm text-text"
        >
          <option value="user_prompt">user_prompt</option>
          <option value="tool_args">tool_args</option>
          <option value="file_upload">file_upload</option>
          <option value="output_export">output_export</option>
        </select>
        <button
          type="button"
          disabled={running || !text.trim()}
          onClick={() => void handleRun()}
          className="rounded border border-border bg-bg px-3 py-1.5 text-sm font-medium text-text hover:bg-surface disabled:opacity-50"
        >
          {running ? "Testing..." : "Test Text"}
        </button>
      </div>

      <textarea
        aria-label="Sample text to test"
        rows={3}
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder="Paste sample text (never saved)..."
        className="w-full rounded border border-border bg-bg p-2.5 text-sm text-text"
      />

      {error && <p role="alert" className="text-xs text-danger">{error}</p>}

      {result && (
        <div className="space-y-1 rounded border border-border bg-bg p-3 text-xs text-text">
          <div>
            Matches: <strong>{result.matched_count}</strong> (Persisted:{" "}
            <strong>{result.persisted ? "yes" : "no"}</strong>)
          </div>
          {result.findings.map((f) => (
            <div key={`${f.rule_id}-${f.category}`}>
              {f.category} → <strong>{f.action}</strong> ({f.redacted_preview})
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
