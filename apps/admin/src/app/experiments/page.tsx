"use client";

import React from "react";
import { ConsentStatus } from "../../components/mlops/ConsentStatus";
import { DatasetCard } from "../../components/mlops/DatasetCard";
import {
  type ExperimentRunRow,
  RunCompareTable,
} from "../../components/mlops/RunCompareTable";

const DEFAULT_RUNS: readonly ExperimentRunRow[] = [
  {
    id: "exp-1",
    name: "qwen2.5-sft-baseline",
    seed: 42,
    commitSha: "a1b2c3d4",
    params: { method: "sft", lr: 1e-4 },
    metrics: { pass_rate: 0.88, latency_p95: 1.42 },
  },
  {
    id: "exp-2",
    name: "qwen2.5-dpo-v2",
    seed: 42,
    commitSha: "e5f6a7b8",
    params: { method: "dpo", lr: 5e-5 },
    metrics: { pass_rate: 0.94, latency_p95: 1.38 },
  },
];

/** Admin experiments page comparing MLOps runs, datasets, and consent lineage. */
export default function AdminExperimentsPage() {
  return (
    <main className="space-y-6 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Experiments &amp; Datasets</h1>
        <p className="text-xs text-text-muted">
          Compare reproducible training runs and inspect consented dataset lineage.
        </p>
      </header>

      <RunCompareTable runs={DEFAULT_RUNS} baselineId="exp-1" />

      <section className="grid gap-4 md:grid-cols-2">
        <DatasetCard
          id="ds-1"
          name="agent-sft-redacted"
          version="v2.1.0"
          rowCount={14200}
          cardKey="s3://mlops/cards/agent-sft-v2.1.md"
          createdBy="ml-research"
          recipeSummary="Redacted multi-step trajectories with explicit training consent."
        />
        <ConsentStatus
          datasetId="ds-1"
          activeCount={14200}
          revokedCount={18}
          deletedCount={18}
          slaCompliant
        />
      </section>
    </main>
  );
}
