"use client";

import React from "react";

export type RolloutStageName = "shadow" | "canary" | "production" | "rolled_back";

export interface RolloutGuardrails {
  readonly successRate: number;
  readonly minSuccessRate: number;
  readonly errorRate: number;
  readonly maxErrorRate: number;
}

export interface RolloutStepperProps {
  readonly id: string;
  readonly subjectRef: string;
  readonly stage: RolloutStageName;
  readonly guardrails: RolloutGuardrails;
  readonly onPromote: (id: string, nextStage: RolloutStageName) => void;
  readonly onRollback: (id: string) => void;
}

const NEXT_STAGE: Readonly<Record<RolloutStageName, RolloutStageName | null>> = {
  shadow: "canary",
  canary: "production",
  production: null,
  rolled_back: null,
};

/** Progressive rollout stage controller with live guardrail enforcement. */
export function RolloutStepper({
  id,
  subjectRef,
  stage,
  guardrails,
  onPromote,
  onRollback,
}: RolloutStepperProps) {
  const guardrailsPass =
    guardrails.successRate >= guardrails.minSuccessRate &&
    guardrails.errorRate <= guardrails.maxErrorRate;
  const nextStage = NEXT_STAGE[stage];
  const canPromote = nextStage !== null && guardrailsPass;

  return (
    <section className="space-y-3 rounded border border-border bg-surface p-4 text-sm">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="font-semibold text-text">{subjectRef}</h3>
          <p className="text-xs text-text-muted">
            Stage: {stage} · Success {(guardrails.successRate * 100).toFixed(1)}% · Error{" "}
            {(guardrails.errorRate * 100).toFixed(1)}%
          </p>
        </div>
        <span
          className={`rounded px-2 py-0.5 text-xs font-medium ${
            guardrailsPass
              ? "bg-emerald-500/10 text-emerald-600"
              : "bg-red-500/10 text-red-600"
          }`}
        >
          {guardrailsPass ? "Guardrails Passing" : "Guardrails Failing"}
        </span>
      </div>

      <div className="flex items-center gap-2">
        {nextStage !== null && (
          <button
            type="button"
            disabled={!canPromote}
            onClick={() => onPromote(id, nextStage)}
            className="rounded bg-accent px-3 py-1 text-xs font-medium text-white disabled:opacity-50"
          >
            Promote to {nextStage}
          </button>
        )}
        <button
          type="button"
          disabled={stage === "rolled_back"}
          onClick={() => onRollback(id)}
          className="rounded border border-border px-3 py-1 text-xs font-medium text-text disabled:opacity-50"
        >
          Rollback
        </button>
      </div>
    </section>
  );
}
