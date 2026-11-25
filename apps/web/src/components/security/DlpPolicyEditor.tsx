"use client";

import React from "react";

export type DlpAction = "allow" | "warn" | "redact" | "block" | "quarantine";
export type DlpScanPoint =
  | "user_prompt"
  | "tool_args"
  | "tool_result"
  | "file_upload"
  | "output_export"
  | "memory_write";

export interface DlpRuleItem {
  readonly rule_id: string;
  readonly category: string;
  readonly scan_point: DlpScanPoint;
  readonly action: DlpAction;
  readonly severity: "low" | "medium" | "high" | "critical";
  readonly enabled: boolean;
}

interface DlpPolicyEditorProps {
  readonly rules: readonly DlpRuleItem[];
  readonly onChange: (next: DlpRuleItem[]) => void;
  readonly onSave: () => void;
  readonly saving?: boolean;
}

const ACTIONS: readonly DlpAction[] = ["allow", "warn", "redact", "block", "quarantine"];

/** Matrix editor mapping data category and scan point to DLP enforcement action. */
export function DlpPolicyEditor({
  rules,
  onChange,
  onSave,
  saving = false,
}: DlpPolicyEditorProps) {
  const updateRule = (idx: number, patch: Partial<DlpRuleItem>) => {
    const next = rules.map((r, i) => (i === idx ? { ...r, ...patch } : r));
    onChange(next);
  };

  return (
    <section className="space-y-4 rounded-lg border border-border bg-surface p-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-semibold text-text">DLP Rules Matrix</h2>
          <p className="text-xs text-text-muted">
            Configure detection categories, scan points, and enforcement actions.
          </p>
        </div>
        <button
          type="button"
          disabled={saving}
          onClick={onSave}
          className="rounded-md bg-accent px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
        >
          {saving ? "Saving..." : "Save Policy"}
        </button>
      </div>

      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border text-xs text-text-muted">
            <th className="py-2">Data Category</th>
            <th className="py-2">Scan Point</th>
            <th className="py-2">Action</th>
            <th className="py-2">Enabled</th>
          </tr>
        </thead>
        <tbody>
          {rules.map((rule, idx) => (
            <tr key={rule.rule_id} className="border-b border-border/60">
              <td className="py-2 font-medium text-text">{rule.category}</td>
              <td className="py-2 text-text-muted">{rule.scan_point}</td>
              <td className="py-2">
                <select
                  aria-label={`Action for ${rule.category}`}
                  value={rule.action}
                  onChange={(e) =>
                    updateRule(idx, { action: e.target.value as DlpAction })
                  }
                  className="rounded border border-border bg-bg px-2 py-1 text-xs text-text"
                >
                  {ACTIONS.map((a) => (
                    <option key={a} value={a}>
                      {a}
                    </option>
                  ))}
                </select>
              </td>
              <td className="py-2">
                <input
                  type="checkbox"
                  aria-label={`Enable ${rule.category}`}
                  checked={rule.enabled}
                  onChange={(e) => updateRule(idx, { enabled: e.target.checked })}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
