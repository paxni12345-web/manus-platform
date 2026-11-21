/**
 * Accessible alert notice displayed when an agent action is denied by policy.
 *
 * Purpose: Inform the user which action was blocked, the policy reason, and optional exception request.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { ShieldAlert, X } from "lucide-react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";

export interface PolicyDeniedNoticeProps {
  readonly action: string;
  readonly reason: string;
  readonly policyName?: string;
  readonly onRequestException?: () => void;
  readonly onDismiss?: () => void;
  readonly className?: string;
}

/** Alert banner explaining a policy-blocked tool or network action. */
export function PolicyDeniedNotice({
  action,
  reason,
  policyName,
  onRequestException,
  onDismiss,
  className,
}: PolicyDeniedNoticeProps) {
  return (
    <div
      role="alert"
      className={twMerge(
        clsx(
          "rounded-xl border border-danger/40 bg-danger/10 p-3.5 text-text",
          className,
        ),
      )}
    >
      <div className="flex items-start gap-3">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-danger">
              Action blocked by policy
            </span>
            {policyName && (
              <span className="rounded bg-surface px-1.5 py-0.5 font-mono text-[11px] text-text-muted">
                {policyName}
              </span>
            )}
          </div>
          <p className="text-xs font-medium text-text">{action}</p>
          <p className="text-xs text-text-muted">{reason}</p>
          {onRequestException && (
            <div className="pt-1.5">
              <Button variant="outline" size="sm" onClick={onRequestException}>
                Request exception
              </Button>
            </div>
          )}
        </div>
        {onDismiss && (
          <Button
            variant="ghost"
            size="icon"
            aria-label="Dismiss policy notice"
            onClick={onDismiss}
          >
            <X className="h-3.5 w-3.5" />
          </Button>
        )}
      </div>
    </div>
  );
}
