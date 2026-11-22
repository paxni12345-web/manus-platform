/**
 * Live security policy DSL editor with inline syntax highlighting, line numbers, and linter feedback.
 *
 * Purpose: Let org admins write, lint, and publish readable security rules safely.
 * Constraints: Zero `any`, accessible labels, < 180 LOC.
 */

"use client";

import { useMemo } from "react";

export interface PolicyLintIssue {
  readonly line: number;
  readonly message: string;
}

export interface PolicyEditorProps {
  readonly value: string;
  readonly onChange: (next: string) => void;
  readonly onSave: () => void;
  readonly saving?: boolean;
  readonly serverErrors?: readonly PolicyLintIssue[];
  readonly serverWarnings?: readonly PolicyLintIssue[];
}

const RULE_PATTERN =
  /^(allow|ask|deny)\s+(tool|domain)\s+([A-Za-z0-9_.*:-]+)(?:\s+when\s+(.+))?$/;

/** Run lightweight client-side lint so admins get instant feedback while typing. */
export function lintPolicyLines(source: string): {
  errors: PolicyLintIssue[];
  warnings: PolicyLintIssue[];
} {
  const errors: PolicyLintIssue[] = [];
  const warnings: PolicyLintIssue[] = [];
  const lines = source.split("\n");
  let activeRules = 0;

  lines.forEach((raw, idx) => {
    const trimmed = raw.trim();
    if (!trimmed || trimmed.startsWith("#")) return;
    const match = RULE_PATTERN.exec(trimmed);
    if (!match) {
      errors.push({
        line: idx + 1,
        message: "Use '<allow|ask|deny> <tool|domain> <target> [when <condition>]'",
      });
      return;
    }
    activeRules += 1;
    if (match[1] === "allow" && match[3] === "*") {
      warnings.push({
        line: idx + 1,
        message: "Wildcard allow rule grants broad access.",
      });
    }
  });

  if (activeRules === 0 && errors.length === 0) {
    warnings.push({ line: 1, message: "No active rules defined yet." });
  }
  return { errors, warnings };
}

/** Policy DSL editor with live line-by-line lint status and publish button. */
export function PolicyEditor({
  value,
  onChange,
  onSave,
  saving = false,
  serverErrors = [],
  serverWarnings = [],
}: PolicyEditorProps) {
  const liveLint = useMemo(() => lintPolicyLines(value), [value]);
  const errors = serverErrors.length > 0 ? serverErrors : liveLint.errors;
  const warnings = serverWarnings.length > 0 ? serverWarnings : liveLint.warnings;
  const lineCount = Math.max(value.split("\n").length, 4);

  return (
    <div className="space-y-3 rounded-lg border border-border bg-surface p-5">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-text">Security Policy Rules</h2>
          <p className="text-xs text-text-muted">
            One rule per line, e.g. <code>ask tool send_email when tainted</code>
          </p>
        </div>
        <button
          type="button"
          onClick={onSave}
          disabled={saving || errors.length > 0}
          className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
        >
          {saving ? "Saving..." : "Publish policy"}
        </button>
      </div>

      <div className="flex overflow-hidden rounded-md border border-border bg-bg font-mono text-sm">
        <div
          aria-hidden="true"
          className="select-none border-r border-border bg-surface px-2.5 py-2 text-right text-xs text-text-muted"
        >
          {Array.from({ length: lineCount }, (_, idx) => (
            <div key={idx + 1} className="leading-6">
              {idx + 1}
            </div>
          ))}
        </div>
        <textarea
          aria-label="Policy rules editor"
          rows={Math.min(Math.max(lineCount, 6), 18)}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          spellCheck={false}
          className="w-full resize-y bg-transparent p-2 leading-6 text-text focus:outline-none"
        />
      </div>

      {errors.length > 0 && (
        <ul role="alert" className="space-y-1 rounded-md border border-danger/40 bg-danger/10 p-3 text-xs text-danger">
          {errors.map((err) => (
            <li key={`${err.line}-${err.message}`}>
              Line {err.line}: {err.message}
            </li>
          ))}
        </ul>
      )}

      {warnings.length > 0 && (
        <ul className="space-y-1 rounded-md border border-border bg-bg p-3 text-xs text-text-muted">
          {warnings.map((warn) => (
            <li key={`${warn.line}-${warn.message}`}>
              Line {warn.line}: {warn.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
