/**
 * VerdictPanel displays overall and per-item blind verification outcomes with evidence.
 *
 * Purpose: Render pass ✓, fail ✗, uncertain ? with screen-reader-friendly ARIA labels/roles.
 * Constraints: Zero `any`, <= 180 LOC.
 */

import React from "react";

import { type CriteriaItem } from "./CriteriaEditor";
import { EvidenceList, type EvidenceRef } from "./EvidenceList";
import { type CheckOutcome, RepairTimeline, type RepairRound } from "./RepairTimeline";

export interface CheckResult {
  criterion_id: string;
  checker: string;
  outcome: CheckOutcome;
  reason: string;
  evidence_refs?: EvidenceRef[];
  location?: string | null;
  confidence?: number;
}

export interface Verdict {
  overall: CheckOutcome;
  per_item: CheckResult[];
  evidence_refs?: EvidenceRef[];
  suggested_fixes?: string[];
  summary?: string;
}

export interface VerdictPanelProps {
  verdict: Verdict;
  criteria?: CriteriaItem[];
  rounds?: RepairRound[];
}

const OUTCOME_BADGE: Record<CheckOutcome, { label: string; aria: string; cls: string }> = {
  pass: {
    label: "pass ✓",
    aria: "Status: pass",
    cls: "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  },
  fail: {
    label: "fail ✗",
    aria: "Status: fail",
    cls: "bg-rose-500/15 text-rose-700 dark:text-rose-300",
  },
  uncertain: {
    label: "uncertain ?",
    aria: "Status: uncertain",
    cls: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  },
};

export function VerdictPanel({
  verdict,
  criteria = [],
  rounds = [],
}: VerdictPanelProps): React.ReactElement {
  const overallBadge = OUTCOME_BADGE[verdict.overall];
  const criteriaById = new Map(criteria.map((c) => [c.id, c.text]));

  return (
    <section aria-label="Verification verdict" className="space-y-4">
      <header className="flex items-center justify-between gap-2 rounded-md border border-border bg-card p-3">
        <div>
          <h3 className="text-sm font-semibold">Verification Verdict</h3>
          {verdict.summary ? (
            <p className="text-xs text-muted-foreground">{verdict.summary}</p>
          ) : null}
        </div>
        <span
          role="status"
          aria-label={`Overall ${overallBadge.aria}`}
          className={`rounded-full px-2.5 py-1 text-xs font-semibold ${overallBadge.cls}`}
        >
          {overallBadge.label}
        </span>
      </header>

      <ul className="space-y-2" role="list" aria-label="Criterion results">
        {verdict.per_item.map((item) => {
          const badge = OUTCOME_BADGE[item.outcome];
          const label = criteriaById.get(item.criterion_id) ?? item.criterion_id;
          return (
            <li
              key={item.criterion_id}
              className="space-y-2 rounded-md border border-border bg-card p-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-medium">{label}</span>
                <span
                  role="status"
                  aria-label={`${label}: ${badge.aria}`}
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${badge.cls}`}
                >
                  {badge.label}
                </span>
              </div>
              <p className="text-xs text-muted-foreground">{item.reason}</p>
              {item.evidence_refs && item.evidence_refs.length > 0 ? (
                <EvidenceList evidence={item.evidence_refs} title="Item evidence" />
              ) : null}
            </li>
          );
        })}
      </ul>

      {verdict.evidence_refs && verdict.evidence_refs.length > 0 ? (
        <EvidenceList evidence={verdict.evidence_refs} title="Overall evidence" />
      ) : null}

      {rounds.length > 0 ? <RepairTimeline rounds={rounds} /> : null}
    </section>
  );
}
