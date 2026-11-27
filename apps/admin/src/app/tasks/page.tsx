"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import type { TaskSummary } from "@agent/contracts";
import { Alert, Badge, SearchInput, Select, Table } from "@agent/ui";
import { adminApi } from "../../lib/admin-api";
import { formatDateTime, formatUsd } from "../../lib/format";

const STATUS_OPTIONS = [
  { value: "", label: "All statuses" },
  { value: "running", label: "Running" },
  { value: "queued", label: "Queued" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
];

export default function AdminTasksPage() {
  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [userFilter, setUserFilter] = useState("");
  const [minCost, setMinCost] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .listTasks({ status: statusFilter || undefined, userId: userFilter || undefined })
      .then((res) => {
        if (active) setTasks(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load tasks");
      });
    return () => {
      active = false;
    };
  }, [statusFilter, userFilter]);

  const filtered = useMemo(() => {
    const threshold = Number(minCost);
    if (!minCost || Number.isNaN(threshold)) return tasks;
    return tasks.filter((t) => Number(t.spent_usd) >= threshold);
  }, [tasks, minCost]);

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">System Tasks</h1>
        <p className="text-xs text-text-muted">Filter tasks by status, user, cost, and inspect execution traces.</p>
      </header>

      <div className="flex flex-wrap items-center gap-3">
        <Select
          options={STATUS_OPTIONS}
          value={statusFilter}
          onChange={setStatusFilter}
          aria-label="Filter by status"
          className="w-44"
        />
        <SearchInput
          value={userFilter}
          onChange={setUserFilter}
          placeholder="Filter by user ID..."
          aria-label="Filter by user ID"
          className="w-56"
        />
        <input
          type="number"
          step="0.01"
          value={minCost}
          onChange={(e) => setMinCost(e.target.value)}
          placeholder="Min cost ($)"
          aria-label="Minimum cost USD"
          className="h-10 w-36 rounded-md border border-border bg-surface px-3 text-sm text-text"
        />
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <Table
        data={filtered.map((t) => ({ ...t }))}
        getRowKey={(row) => row.id}
        emptyMessage="No tasks match current filters"
        columns={[
          {
            key: "id",
            header: "Task ID",
            accessor: (r) => (
              <Link href={`/tasks/${r.id}`} className="font-mono text-xs text-primary hover:underline">
                {r.id}
              </Link>
            ),
          },
          { key: "title", header: "Title", accessor: (r) => r.title ?? "Untitled" },
          { key: "status", header: "Status", accessor: (r) => <Badge size="sm">{r.status}</Badge> },
          { key: "cost", header: "Cost", align: "right", accessor: (r) => formatUsd(r.spent_usd) },
          { key: "created", header: "Created", accessor: (r) => formatDateTime(r.created_at) },
        ]}
      />
    </div>
  );
}
