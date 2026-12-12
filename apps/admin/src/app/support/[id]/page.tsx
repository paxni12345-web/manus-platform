"use client";

import React, { use, useState } from "react";
import { ImpersonationBanner } from "../../../components/support/ImpersonationBanner";
import { TaskInspectorPanel } from "../../../components/support/TaskInspectorPanel";

/** Single support case view with timeline, task inspector, impersonation, and refund. */
export default function AdminSupportDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const [impersonating, setImpersonating] = useState(false);
  const [refunded, setRefunded] = useState(false);

  return (
    <main className="space-y-5 p-6">
      <ImpersonationBanner
        active={impersonating}
        targetUserId="usr_101"
        reason={`Support case ${id} troubleshooting`}
        remainingSeconds={900}
        onEndSession={() => setImpersonating(false)}
      />

      <header className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-text">Support Case {id}</h1>
          <p className="text-xs text-text-muted">Timeline, masked task inspector, and actions.</p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setImpersonating(true)}
            className="rounded border border-border px-3 py-1.5 text-xs font-medium text-text"
          >
            Start Impersonation
          </button>
          <button
            type="button"
            onClick={() => setRefunded(true)}
            className="rounded bg-accent px-3 py-1.5 text-xs font-medium text-white"
          >
            {refunded ? "Refund Issued" : "Issue Refund"}
          </button>
        </div>
      </header>

      <TaskInspectorPanel
        taskId="tsk_901"
        status="failed"
        promptPreview="Analyze quarterly revenue CSV and export summary."
      />
    </main>
  );
}
