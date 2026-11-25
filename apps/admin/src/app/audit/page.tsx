"use client";

import { useEffect, useState } from "react";
import { Alert, Badge, Table } from "@agent/ui";
import { adminApi, type AuditLogEntry } from "../../lib/admin-api";
import { formatDateTime } from "../../lib/format";

export default function AdminAuditPage() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    adminApi
      .listAuditLogs()
      .then((res) => {
        if (active) setLogs(res.items);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load audit log");
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-4">
      <header>
        <h1 className="text-xl font-bold text-text">Admin Audit Log</h1>
        <p className="text-xs text-text-muted">
          Immutable log of all privileged operations, break-glass grants, and moderation actions.
        </p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <Table
        data={logs.map((l) => ({ ...l }))}
        getRowKey={(row) => row.id}
        emptyMessage="No audit entries recorded"
        columns={[
          { key: "time", header: "Timestamp", accessor: (r) => formatDateTime(r.created_at) },
          { key: "actor", header: "Actor", accessor: (r) => r.actor_email },
          { key: "action", header: "Action", accessor: (r) => <Badge size="sm">{r.action}</Badge> },
          {
            key: "target",
            header: "Target",
            accessor: (r) => <span className="font-mono text-xs">{r.target_type}:{r.target_id}</span>,
          },
          { key: "reason", header: "Reason", accessor: (r) => r.reason ?? "—" },
        ]}
      />
    </div>
  );
}
