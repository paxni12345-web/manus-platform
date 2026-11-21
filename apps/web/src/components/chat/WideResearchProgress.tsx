/**
 * Live progress indicator for parallel Wide Research sub-tasks.
 *
 * Purpose: Display done, failed, and total counts with a live progress bar and optional worker list.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";

export interface WideResearchBranch {
  readonly id: string;
  readonly label: string;
  readonly status: "pending" | "running" | "done" | "failed";
}

export interface WideResearchProgressProps {
  readonly title?: string;
  readonly done: number;
  readonly failed: number;
  readonly total: number;
  readonly branches?: readonly WideResearchBranch[];
  readonly onCancel?: () => void;
  readonly className?: string;
}

/** Live progress panel showing done/failed/total counts for wide research. */
export function WideResearchProgress({
  title = "Wide Research",
  done,
  failed,
  total,
  branches = [],
  onCancel,
  className,
}: WideResearchProgressProps) {
  const safeTotal = Math.max(0, total);
  const completed = Math.min(safeTotal, Math.max(0, done) + Math.max(0, failed));
  const percent = safeTotal > 0 ? Math.round((completed / safeTotal) * 100) : 0;
  const isFinished = safeTotal > 0 && completed >= safeTotal;

  return (
    <section
      aria-label={title}
      className={twMerge(
        clsx(
          "rounded-xl border border-border bg-surface p-3.5 text-text shadow-panel",
          className,
        ),
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {!isFinished ? (
            <Loader2 className="h-4 w-4 animate-spin text-primary" aria-hidden="true" />
          ) : failed > 0 ? (
            <AlertCircle className="h-4 w-4 text-warning" aria-hidden="true" />
          ) : (
            <CheckCircle2 className="h-4 w-4 text-success" aria-hidden="true" />
          )}
          <span className="text-sm font-semibold">{title}</span>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="font-mono font-medium text-text">
            {done} done
          </span>
          {failed > 0 && (
            <span className="font-mono font-medium text-danger">
              {failed} failed
            </span>
          )}
          <span className="font-mono text-text-muted">
            / {safeTotal} total
          </span>
          {onCancel && !isFinished && (
            <Button variant="ghost" size="sm" onClick={onCancel}>
              Cancel
            </Button>
          )}
        </div>
      </div>

      <div
        role="progressbar"
        aria-valuenow={percent}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`${title} progress`}
        className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-surface-elevated"
      >
        <div
          className={clsx(
            "h-full transition-all duration-300",
            failed > 0 && isFinished ? "bg-warning" : "bg-primary",
          )}
          style={{ width: `${percent}%` }}
        />
      </div>

      {branches.length > 0 && (
        <ul className="mt-2.5 grid gap-1.5 sm:grid-cols-2">
          {branches.map((branch) => (
            <li
              key={branch.id}
              className="flex items-center justify-between gap-2 rounded-md border border-border/60 bg-bg/50 px-2.5 py-1.5 text-xs"
            >
              <span className="truncate">{branch.label}</span>
              <span
                className={clsx(
                  "shrink-0 font-mono text-[11px] capitalize",
                  branch.status === "done" && "text-success",
                  branch.status === "failed" && "text-danger",
                  branch.status === "running" && "text-primary",
                  branch.status === "pending" && "text-text-muted",
                )}
              >
                {branch.status}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
