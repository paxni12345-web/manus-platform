"use client";

import React, { useState } from "react";
import {
  type RolloutGuardrails,
  type RolloutStageName,
  RolloutStepper,
} from "../../components/mlops/RolloutStepper";

export interface RolloutItem {
  readonly id: string;
  readonly subjectRef: string;
  readonly stage: RolloutStageName;
  readonly guardrails: RolloutGuardrails;
}

export interface AdminRolloutsPageProps {
  readonly initialRollouts?: readonly RolloutItem[];
}

const DEFAULT_ROLLOUTS: readonly RolloutItem[] = [
  {
    id: "ro-1",
    subjectRef: "qwen-sft-v2",
    stage: "shadow",
    guardrails: {
      successRate: 0.97,
      minSuccessRate: 0.95,
      errorRate: 0.02,
      maxErrorRate: 0.05,
    },
  },
];

/** Admin rollout control page requiring two-step confirmation before promotion. */
export default function AdminRolloutsPage({
  initialRollouts = DEFAULT_ROLLOUTS,
}: AdminRolloutsPageProps) {
  const [rollouts, setRollouts] = useState<readonly RolloutItem[]>(initialRollouts);
  const [pendingPromote, setPendingPromote] = useState<{
    id: string;
    nextStage: RolloutStageName;
  } | null>(null);
  const [reasonConfirmed, setReasonConfirmed] = useState(false);

  const requestPromote = (id: string, nextStage: RolloutStageName) => {
    setPendingPromote({ id, nextStage });
    setReasonConfirmed(false);
  };

  const confirmPromote = () => {
    if (!pendingPromote || !reasonConfirmed) return;
    setRollouts((prev) =>
      prev.map((r) =>
        r.id === pendingPromote.id ? { ...r, stage: pendingPromote.nextStage } : r,
      ),
    );
    setPendingPromote(null);
    setReasonConfirmed(false);
  };

  const rollback = (id: string) => {
    setRollouts((prev) =>
      prev.map((r) => (r.id === id ? { ...r, stage: "rolled_back" } : r)),
    );
    if (pendingPromote?.id === id) {
      setPendingPromote(null);
    }
  };

  return (
    <main className="space-y-4 p-6">
      <header>
        <h1 className="text-xl font-bold text-text">Model &amp; Prompt Rollouts</h1>
        <p className="text-xs text-text-muted">
          Progressive shadow, canary, and production promotion with two-step confirmation.
        </p>
      </header>

      <div className="space-y-3">
        {rollouts.map((r) => (
          <RolloutStepper
            key={r.id}
            id={r.id}
            subjectRef={r.subjectRef}
            stage={r.stage}
            guardrails={r.guardrails}
            onPromote={requestPromote}
            onRollback={rollback}
          />
        ))}
      </div>

      {pendingPromote && (
        <div
          role="dialog"
          aria-label="Confirm rollout promotion"
          className="space-y-2 rounded border border-border bg-surface p-4 text-xs"
        >
          <p className="font-semibold text-text">
            Confirm promotion of {pendingPromote.id} to {pendingPromote.nextStage}
          </p>
          <label className="flex items-center gap-2 text-text">
            <input
              type="checkbox"
              checked={reasonConfirmed}
              onChange={(e) => setReasonConfirmed(e.target.checked)}
            />
            I verify live guardrails and approve this stage promotion
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={!reasonConfirmed}
              onClick={confirmPromote}
              className="rounded bg-accent px-3 py-1 font-medium text-white disabled:opacity-50"
            >
              Confirm Promotion
            </button>
            <button
              type="button"
              onClick={() => setPendingPromote(null)}
              className="rounded border border-border px-3 py-1 text-text"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </main>
  );
}
