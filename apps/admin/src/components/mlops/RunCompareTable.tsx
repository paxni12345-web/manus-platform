"use client";

import React from "react";

export interface ExperimentRunRow {
  readonly id: string;
  readonly name: string;
  readonly seed: number;
  readonly commitSha: string;
  readonly params: Readonly<Record<string, string | number | boolean>>;
  readonly metrics: Readonly<Record<string, number>>;
}

export interface RunCompareTableProps {
  readonly runs: readonly ExperimentRunRow[];
  readonly baselineId?: string;
}

/** Side-by-side comparison table for reproducible MLOps experiment runs. */
export function RunCompareTable({ runs, baselineId }: RunCompareTableProps) {
  const metricKeys = Array.from(
    new Set(runs.flatMap((r) => Object.keys(r.metrics))),
  ).sort();
  const baseline = runs.find((r) => r.id === baselineId) ?? runs[0];

  return (
    <div className="overflow-x-auto rounded border border-border bg-surface">
      <table className="w-full text-left text-xs">
        <thead className="border-b border-border bg-surface-muted text-text-muted">
          <tr>
            <th className="px-3 py-2">Run</th>
            <th className="px-3 py-2">Seed</th>
            <th className="px-3 py-2">Commit</th>
            {metricKeys.map((k) => (
              <th key={k} className="px-3 py-2">
                {k}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {runs.map((run) => (
            <tr key={run.id} className="text-text">
              <td className="px-3 py-2 font-medium">{run.name}</td>
              <td className="px-3 py-2">{run.seed}</td>
              <td className="px-3 py-2 font-mono">{run.commitSha.slice(0, 7)}</td>
              {metricKeys.map((k) => {
                const val = run.metrics[k];
                const baseVal = baseline?.metrics[k];
                const delta =
                  val !== undefined && baseVal !== undefined && run.id !== baseline?.id
                    ? val - baseVal
                    : null;
                return (
                  <td key={k} className="px-3 py-2">
                    {val !== undefined ? val.toFixed(3) : "—"}
                    {delta !== null && (
                      <span className="ml-1 text-text-muted">
                        ({delta >= 0 ? "+" : ""}
                        {delta.toFixed(3)})
                      </span>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
