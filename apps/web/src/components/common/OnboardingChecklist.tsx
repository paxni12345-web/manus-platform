/**
 * Interactive onboarding checklist with progress indicator and step completion tracking.
 *
 * Purpose: Guide new users through initial workspace setup steps.
 */

"use client";

import { CheckCircle2, Circle, X } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/Button";

export interface OnboardingStep {
  readonly id: string;
  readonly title: string;
  readonly description?: string;
  readonly completed: boolean;
  readonly href?: string;
}

export interface OnboardingChecklistProps {
  readonly steps: readonly OnboardingStep[];
  readonly onToggleStep?: (stepId: string) => void;
  readonly onDismiss?: () => void;
}

/** Progress checklist for workspace onboarding steps. */
export function OnboardingChecklist({
  steps,
  onToggleStep,
  onDismiss,
}: OnboardingChecklistProps) {
  const completedCount = steps.filter((s) => s.completed).length;
  const totalCount = steps.length;
  const pct = totalCount > 0 ? Math.round((completedCount / totalCount) * 100) : 0;

  return (
    <section
      aria-label="Onboarding checklist"
      className="rounded-xl border border-border bg-surface p-6 shadow-sm"
    >
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-text">Getting started</h2>
          <p className="text-xs text-text-muted">
            {completedCount} of {totalCount} completed
          </p>
        </div>
        {onDismiss && (
          <Button
            variant="ghost"
            size="icon"
            aria-label="Dismiss checklist"
            onClick={onDismiss}
          >
            <X className="h-4 w-4" />
          </Button>
        )}
      </div>

      <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-surface-elevated">
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>

      <ul className="mt-4 space-y-2.5">
        {steps.map((step) => (
          <li
            key={step.id}
            className="flex items-start justify-between gap-3 rounded-lg border border-border p-3"
          >
            <button
              type="button"
              onClick={() => onToggleStep?.(step.id)}
              className="flex flex-1 items-start gap-3 text-left"
            >
              {step.completed ? (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
              ) : (
                <Circle className="mt-0.5 h-4 w-4 shrink-0 text-text-muted" />
              )}
              <div>
                <div
                  className={`text-sm font-medium ${
                    step.completed ? "line-through text-text-muted" : "text-text"
                  }`}
                >
                  {step.title}
                </div>
                {step.description && (
                  <div className="text-xs text-text-muted">{step.description}</div>
                )}
              </div>
            </button>

            {step.href && (
              <Link
                href={step.href}
                className="shrink-0 text-xs font-medium text-primary hover:underline"
              >
                Open
              </Link>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
