"use client";

import { use, useEffect, useMemo, useState } from "react";
import type { TaskDetailResponse } from "@agent/contracts";
import { Alert, Badge, Button } from "@agent/ui";
import { StepDetail, type StepDetailData } from "../../../components/StepDetail";
import { TaskInspector, type TimelineEntry } from "../../../components/TaskInspector";
import { adminApi } from "../../../lib/admin-api";
import { formatUsd } from "../../../lib/format";

export default function AdminTaskDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const [task, setTask] = useState<TaskDetailResponse | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [killing, setKilling] = useState(false);

  useEffect(() => {
    let active = true;
    adminApi
      .getTaskDetail(id)
      .then((res) => {
        if (active) setTask(res);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load task");
      });
    return () => {
      active = false;
    };
  }, [id]);

  const entries: TimelineEntry[] = useMemo(() => {
    if (!task?.steps) return [];
    return task.steps.map((step) => ({
      id: step.id,
      kind: "step",
      title: step.tool || `Step ${step.seq}`,
      status: step.status,
      timestamp: task.created_at,
      summary: step.result_ref ?? undefined,
    }));
  }, [task]);

  const selectedStep: StepDetailData | null = useMemo(() => {
    const found = task?.steps?.find((s) => s.id === selectedId);
    if (!found) return null;
    return {
      id: found.id,
      title: found.tool || `Step ${found.seq}`,
      status: found.status,
      durationMs: found.duration_ms ?? 0,
      costUsd: found.cost_usd,
      args: found.args,
      result: { status: found.status, result_ref: found.result_ref ?? null },
    };
  }, [task, selectedId]);

  const handleKill = async () => {
    setKilling(true);
    try {
      const res = await adminApi.killTask(id, "Killed by admin from task inspector");
      setTask((prev) => (prev ? { ...prev, status: res.status } : prev));
    } finally {
      setKilling(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-text">Task Inspector: {id}</h1>
          {task ? (
            <div className="mt-1 flex items-center gap-2 text-xs text-text-muted">
              <Badge size="sm">{task.status}</Badge>
              <span>Total Cost: {formatUsd(task.spent_usd)}</span>
            </div>
          ) : null}
        </div>
        <Button variant="danger" size="sm" loading={killing} onClick={() => void handleKill()}>
          Kill Task
        </Button>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <TaskInspector
          entries={entries}
          selectedId={selectedId}
          onSelect={(entry) => setSelectedId(entry.id)}
        />
        <StepDetail step={selectedStep} />
      </div>
    </div>
  );
}
