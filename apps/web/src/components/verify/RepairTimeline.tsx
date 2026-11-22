/**
 * RepairTimeline renders bounded blind-verifier repair rounds and applied fixes.
 *
 * Purpose: Show each repair iteration, failed criteria, fixes applied, and round outcome.
 * Constraints: Zero `any`, <= 150 LOC.
 */

import React from "react";

export type CheckOutcome = "pass" | "fail" | "uncertain";

export interface RepairRound {
  round_number: number;
  failed_criteria_ids: string[];
  fixes_applied: string[];
  rechecked_ids: string[];
  verdict: {
    overall: CheckOutcome;
    summary?: string;
  };
  cost_usd?: string | number;
}

export interface RepairTimelineProps {
  rounds: RepairRound[];
}

export function RepairTimeline({ rounds }: RepairTimelineProps): React.ReactElement {
  if (rounds.length === 0) {
    return (
      <p className="text-xs text-muted-foreground">
        No repair rounds needed.
      </p>
    );
  }

  return (
    <section aria-label="Repair timeline" className="space-y-2">
      <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
        Repair Timeline
      </h4>
      <ol className="space-y-2" aria-label="Repair rounds">
        {rounds.map((round) => (
          <li
            key={round.round_number}
            className="rounded-md border border-border bg-card p-2.5 text-xs"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold">
                Round {round.round_number}
              </span>
              <span
                className="rounded px-1.5 py-0.5 text-[11px] font-medium"
                aria-label={`Round ${round.round_number} outcome: ${round.verdict.overall}`}
              >
                {round.verdict.overall}
              </span>
            </div>
            {round.failed_criteria_ids.length > 0 ? (
              <p className="mt-1 text-muted-foreground">
                Failed: {round.failed_criteria_ids.join(", ")}
              </p>
            ) : null}
            {round.fixes_applied.length > 0 ? (
              <ul className="mt-1 list-disc pl-4 text-foreground" aria-label={`Fixes in round ${round.round_number}`}>
                {round.fixes_applied.map((fix, idx) => (
                  <li key={`${round.round_number}-fix-${idx}`}>{fix}</li>
                ))}
              </ul>
            ) : null}
          </li>
        ))}
      </ol>
    </section>
  );
}
