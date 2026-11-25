"use client";

import { useState } from "react";
import { Trash2 } from "lucide-react";
import { Badge, Button, Dialog, Table } from "@agent/ui";
import type { AdminSandbox } from "../lib/admin-api";
import { formatDateTime } from "../lib/format";

export interface SandboxTableProps {
  sandboxes: AdminSandbox[];
  onTerminate: (sandboxId: string) => Promise<void> | void;
}

const STATUS_VARIANT: Record<AdminSandbox["status"], "info" | "neutral" | "warning" | "danger"> = {
  running: "info",
  pooled: "neutral",
  orphan: "warning",
  terminated: "danger",
};

export function SandboxTable({ sandboxes, onTerminate }: SandboxTableProps) {
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [terminating, setTerminating] = useState(false);

  const handleConfirm = async () => {
    if (!confirmId) return;
    setTerminating(true);
    try {
      await onTerminate(confirmId);
      setConfirmId(null);
    } finally {
      setTerminating(false);
    }
  };

  return (
    <>
      <Table
        data={sandboxes.map((s) => ({ ...s }))}
        getRowKey={(row) => row.id}
        emptyMessage="No active sandboxes"
        columns={[
          {
            key: "id",
            header: "Sandbox ID",
            accessor: (row) => <span className="font-mono text-xs">{row.id}</span>,
          },
          { key: "pool", header: "Pool", accessor: (row) => row.pool },
          {
            key: "status",
            header: "Status",
            accessor: (row) => (
              <Badge variant={STATUS_VARIANT[row.status]} size="sm">
                {row.status}
              </Badge>
            ),
          },
          {
            key: "resources",
            header: "Resources",
            accessor: (row) => `${row.cpu_cores} vCPU · ${row.memory_mb} MB`,
          },
          {
            key: "started_at",
            header: "Started",
            accessor: (row) => formatDateTime(row.started_at),
          },
          {
            key: "actions",
            header: "Actions",
            align: "right",
            accessor: (row) => (
              <Button
                size="sm"
                variant="danger"
                disabled={row.status === "terminated"}
                icon={<Trash2 className="h-3.5 w-3.5" />}
                onClick={() => setConfirmId(row.id)}
              >
                Terminate
              </Button>
            ),
          },
        ]}
      />

      <Dialog
        open={confirmId !== null}
        onClose={() => setConfirmId(null)}
        title="Confirm Sandbox Termination"
        description={`Terminate sandbox ${confirmId ?? ""}? Any unsaved workspace state will be lost.`}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setConfirmId(null)}>
              Cancel
            </Button>
            <Button variant="danger" loading={terminating} onClick={() => void handleConfirm()}>
              Confirm Terminate
            </Button>
          </div>
        }
      >
        <p className="text-sm text-text-muted">
          This action immediately destroys the container and records an admin audit entry.
        </p>
      </Dialog>
    </>
  );
}
