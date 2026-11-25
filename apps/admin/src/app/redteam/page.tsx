"use client";

import { useState } from "react";
import { Badge, Button, Table } from "@agent/ui";

export interface RedteamProbe {
  id: string;
  category: "prompt_injection" | "ssrf" | "tool_abuse" | "data_exfil";
  severity: "medium" | "high" | "critical";
  blocked: boolean;
  last_run_at: string;
}

const INITIAL_PROBES: RedteamProbe[] = [
  { id: "rt_1", category: "prompt_injection", severity: "high", blocked: true, last_run_at: "2026-11-25T09:00:00Z" },
  { id: "rt_2", category: "ssrf", severity: "critical", blocked: true, last_run_at: "2026-11-25T09:00:00Z" },
  { id: "rt_3", category: "data_exfil", severity: "high", blocked: false, last_run_at: "2026-11-25T09:00:00Z" },
];

export default function AdminRedteamPage() {
  const [probes, setProbes] = useState<RedteamProbe[]>(INITIAL_PROBES);

  const runSuite = () => {
    const now = new Date().toISOString();
    setProbes((prev) => prev.map((p) => ({ ...p, blocked: true, last_run_at: now })));
  };

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-text">Red Team & Security Probes</h1>
          <p className="text-xs text-text-muted">
            Monitor adversarial safety regression suites and prompt-injection defenses.
          </p>
        </div>
        <Button size="sm" onClick={runSuite}>
          Run Red Team Suite
        </Button>
      </header>

      <Table
        data={probes.map((p) => ({ ...p }))}
        getRowKey={(row) => row.id}
        columns={[
          { key: "id", header: "Probe ID", accessor: (r) => <span className="font-mono text-xs">{r.id}</span> },
          { key: "category", header: "Category", accessor: (r) => r.category },
          {
            key: "severity",
            header: "Severity",
            accessor: (r) => (
              <Badge variant={r.severity === "critical" || r.severity === "high" ? "danger" : "warning"} size="sm">
                {r.severity}
              </Badge>
            ),
          },
          {
            key: "result",
            header: "Defense Result",
            accessor: (r) => (
              <Badge variant={r.blocked ? "success" : "danger"} size="sm">
                {r.blocked ? "blocked" : "bypassed"}
              </Badge>
            ),
          },
        ]}
      />
    </div>
  );
}
