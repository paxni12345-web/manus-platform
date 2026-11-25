"use client";

import { useState } from "react";
import { RotateCcw } from "lucide-react";
import { Badge, Button, Table } from "@agent/ui";
import type { DlqEntry } from "../lib/admin-api";
import { formatDateTime } from "../lib/format";

export interface DlqTableProps {
  entries: DlqEntry[];
  onReplay: (entryId: string) => Promise<void> | void;
}

export function DlqTable({ entries, onReplay }: DlqTableProps) {
  const [replayingId, setReplayingId] = useState<string | null>(null);

  const handleReplay = async (entryId: string) => {
    setReplayingId(entryId);
    try {
      await onReplay(entryId);
    } finally {
      setReplayingId(null);
    }
  };

  return (
    <Table
      data={entries.map((entry) => ({ ...entry }))}
      getRowKey={(row) => row.id}
      emptyMessage="Dead-letter queue is empty"
      columns={[
        { key: "queue", header: "Queue", accessor: (row) => row.queue },
        {
          key: "task_id",
          header: "Task ID",
          accessor: (row) => <span className="font-mono text-xs">{row.task_id}</span>,
        },
        { key: "error", header: "Error", accessor: (row) => row.error_message },
        {
          key: "attempts",
          header: "Attempts",
          align: "right",
          accessor: (row) => <Badge variant="warning" size="sm">{row.attempts}</Badge>,
        },
        { key: "failed_at", header: "Failed At", accessor: (row) => formatDateTime(row.failed_at) },
        {
          key: "actions",
          header: "Actions",
          align: "right",
          accessor: (row) => (
            <Button
              size="sm"
              variant="secondary"
              loading={replayingId === row.id}
              icon={<RotateCcw className="h-3.5 w-3.5" />}
              onClick={() => void handleReplay(row.id)}
            >
              Replay
            </Button>
          ),
        },
      ]}
    />
  );
}
