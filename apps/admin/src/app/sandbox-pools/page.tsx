"use client";

import { useState } from "react";
import { Badge, Button, Table } from "@agent/ui";

export interface SandboxPool {
  id: string;
  runtime: "docker" | "firecracker" | "gvisor";
  warm_count: number;
  target_warm: number;
  max_capacity: number;
  status: "healthy" | "scaling";
}

const INITIAL_POOLS: SandboxPool[] = [
  { id: "pool_python", runtime: "gvisor", warm_count: 12, target_warm: 12, max_capacity: 60, status: "healthy" },
  { id: "pool_browser", runtime: "docker", warm_count: 3, target_warm: 8, max_capacity: 30, status: "scaling" },
];

export default function AdminSandboxPoolsPage() {
  const [pools, setPools] = useState<SandboxPool[]>(INITIAL_POOLS);

  const adjustWarmTarget = (id: string, delta: number) => {
    setPools((prev) =>
      prev.map((p) => {
        if (p.id !== id) return p;
        const nextTarget = Math.max(0, Math.min(p.max_capacity, p.target_warm + delta));
        return {
          ...p,
          target_warm: nextTarget,
          status: p.warm_count === nextTarget ? "healthy" : "scaling",
        };
      }),
    );
  };

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Sandbox Warm Pools</h1>
        <p className="text-xs text-text-muted">
          Manage pre-warmed container pool targets and runtime capacity.
        </p>
      </header>

      <Table
        data={pools.map((p) => ({ ...p }))}
        getRowKey={(row) => row.id}
        columns={[
          { key: "id", header: "Pool ID", accessor: (r) => <span className="font-mono text-xs">{r.id}</span> },
          { key: "runtime", header: "Runtime", accessor: (r) => r.runtime },
          { key: "warm", header: "Warm / Target", accessor: (r) => `${r.warm_count} / ${r.target_warm}` },
          { key: "max", header: "Max Capacity", align: "right", accessor: (r) => r.max_capacity },
          {
            key: "status",
            header: "Status",
            accessor: (r) => (
              <Badge variant={r.status === "healthy" ? "success" : "warning"} size="sm">
                {r.status}
              </Badge>
            ),
          },
          {
            key: "actions",
            header: "Target Warm",
            align: "right",
            accessor: (r) => (
              <div className="flex justify-end gap-1.5">
                <Button size="sm" variant="secondary" onClick={() => adjustWarmTarget(r.id, -1)}>
                  -1
                </Button>
                <Button size="sm" variant="secondary" onClick={() => adjustWarmTarget(r.id, 1)}>
                  +1
                </Button>
              </div>
            ),
          },
        ]}
      />
    </div>
  );
}
