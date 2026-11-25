"use client";

import React from "react";

export interface ComplianceControlRow {
  readonly id: string;
  readonly framework: string;
  readonly title: string;
  readonly status: "pass" | "fail" | "skip" | "unknown";
  readonly automated: boolean;
}

interface ControlTableProps {
  readonly controls: readonly ComplianceControlRow[];
}

const STATUS_STYLE: Record<ComplianceControlRow["status"], string> = {
  pass: "text-success",
  fail: "text-danger",
  skip: "text-text-muted",
  unknown: "text-warning",
};

/** Displays SOC 2 / ISO 27001 compliance controls and latest evaluation status. */
export function ControlTable({ controls }: ControlTableProps) {
  return (
    <section className="rounded-lg border border-border bg-surface p-5">
      <h2 className="mb-3 text-base font-semibold text-text">Compliance Controls</h2>
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border text-xs text-text-muted">
            <th className="py-2">Control</th>
            <th className="py-2">Framework</th>
            <th className="py-2">Mode</th>
            <th className="py-2">Status</th>
          </tr>
        </thead>
        <tbody>
          {controls.map((c) => (
            <tr key={c.id} className="border-b border-border/60">
              <td className="py-2 font-medium text-text">{c.title}</td>
              <td className="py-2 text-text-muted">{c.framework}</td>
              <td className="py-2 text-xs text-text-muted">
                {c.automated ? "Automated" : "Manual"}
              </td>
              <td className={`py-2 font-semibold uppercase ${STATUS_STYLE[c.status]}`}>
                {c.status}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
