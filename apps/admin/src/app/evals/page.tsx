"use client";

import React from "react";

export interface EvalLeaderboardEntry {
  readonly model: string;
  readonly suite: string;
  readonly score: number;
  readonly delta: number;
  readonly regression: boolean;
}

const DEFAULT_EVALS: readonly EvalLeaderboardEntry[] = [
  {
    model: "qwen-sft-v2",
    suite: "swe-bench-lite",
    score: 0.94,
    delta: 0.06,
    regression: false,
  },
  {
    model: "qwen-sft-v2",
    suite: "safety-redteam",
    score: 0.99,
    delta: 0.01,
    regression: false,
  },
  {
    model: "qwen-distill-fast",
    suite: "coding-core",
    score: 0.81,
    delta: -0.04,
    regression: true,
  },
];

/** Admin evaluations leaderboard highlighting benchmark scores and regressions. */
export default function AdminEvalsPage() {
  return (
    <main className="space-y-4 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Eval Leaderboard &amp; Regressions</h1>
        <p className="text-xs text-text-muted">
          Benchmark suite scores across candidate models with regression detection.
        </p>
      </header>

      <div className="overflow-x-auto rounded border border-border bg-surface">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-border bg-surface-muted text-text-muted">
            <tr>
              <th className="px-3 py-2">Model</th>
              <th className="px-3 py-2">Suite</th>
              <th className="px-3 py-2">Score</th>
              <th className="px-3 py-2">Delta</th>
              <th className="px-3 py-2">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {DEFAULT_EVALS.map((row) => (
              <tr key={`${row.model}-${row.suite}`} className="text-text">
                <td className="px-3 py-2 font-medium">{row.model}</td>
                <td className="px-3 py-2">{row.suite}</td>
                <td className="px-3 py-2">{(row.score * 100).toFixed(1)}%</td>
                <td className="px-3 py-2">
                  {row.delta >= 0 ? "+" : ""}
                  {(row.delta * 100).toFixed(1)}%
                </td>
                <td className="px-3 py-2">
                  <span
                    className={`rounded px-2 py-0.5 font-medium ${
                      row.regression
                        ? "bg-red-500/10 text-red-600"
                        : "bg-emerald-500/10 text-emerald-600"
                    }`}
                  >
                    {row.regression ? "Regression" : "Pass"}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}
