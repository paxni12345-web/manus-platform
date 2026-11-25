"use client";

import { useState } from "react";
import { Badge, Button, Table } from "@agent/ui";

export interface VerificationRun {
  id: string;
  task_id: string;
  verifier: "critic" | "test-runner" | "citation-check";
  score: number;
  status: "passed" | "failed" | "needs_review";
}

const INITIAL_RUNS: VerificationRun[] = [
  { id: "ver_1", task_id: "task_101", verifier: "critic", score: 0.94, status: "passed" },
  { id: "ver_2", task_id: "task_102", verifier: "citation-check", score: 0.42, status: "needs_review" },
];

export default function AdminVerificationPage() {
  const [runs, setRuns] = useState<VerificationRun[]>(INITIAL_RUNS);

  const overrideStatus = (id: string, status: VerificationRun["status"]) => {
    setRuns((prev) => prev.map((r) => (r.id === id ? { ...r, status } : r)));
  };

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Verification & Critic Runs</h1>
        <p className="text-xs text-text-muted">
          Inspect automated verifier scores and override escalated verification gates.
        </p>
      </header>

      <Table
        data={runs.map((r) => ({ ...r }))}
        getRowKey={(row) => row.id}
        columns={[
          { key: "id", header: "Run ID", accessor: (r) => <span className="font-mono text-xs">{r.id}</span> },
          { key: "task", header: "Task ID", accessor: (r) => <span className="font-mono text-xs">{r.task_id}</span> },
          { key: "verifier", header: "Verifier", accessor: (r) => r.verifier },
          { key: "score", header: "Score", align: "right", accessor: (r) => r.score.toFixed(2) },
          {
            key: "status",
            header: "Status",
            accessor: (r) => (
              <Badge
                variant={r.status === "passed" ? "success" : r.status === "failed" ? "danger" : "warning"}
                size="sm"
              >
                {r.status}
              </Badge>
            ),
          },
          {
            key: "actions",
            header: "Override",
            align: "right",
            accessor: (r) => (
              <div className="flex justify-end gap-1.5">
                <Button size="sm" variant="secondary" onClick={() => overrideStatus(r.id, "passed")}>
                  Mark Passed
                </Button>
                <Button size="sm" variant="danger" onClick={() => overrideStatus(r.id, "failed")}>
                  Mark Failed
                </Button>
              </div>
            ),
          },
        ]}
      />
    </div>
  );
}
