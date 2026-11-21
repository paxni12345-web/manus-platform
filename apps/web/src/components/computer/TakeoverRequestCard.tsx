/**
 * Card prompting the user to accept or decline a browser takeover request.
 *
 * Purpose: Surface agent takeover requests (CAPTCHA/login/2FA) with accept/decline actions.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { Globe, Hand } from "lucide-react";
import { twMerge } from "tailwind-merge";

import { Button } from "@/components/ui/Button";

export interface TakeoverRequestCardProps {
  readonly reason: string;
  readonly url?: string;
  readonly timeoutSeconds?: number;
  readonly loading?: boolean;
  readonly onAccept: () => void | Promise<void>;
  readonly onDecline?: () => void | Promise<void>;
  readonly className?: string;
}

/** Prompt card shown when the agent requests manual browser takeover. */
export function TakeoverRequestCard({
  reason,
  url,
  timeoutSeconds,
  loading = false,
  onAccept,
  onDecline,
  className,
}: TakeoverRequestCardProps) {
  return (
    <section
      role="alert"
      aria-label="Takeover requested"
      className={twMerge(
        clsx(
          "rounded-xl border border-warning/40 bg-surface p-4 text-text shadow-panel",
          className,
        ),
      )}
    >
      <div className="flex items-start gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-warning/15 text-warning">
          <Hand className="h-4 w-4" aria-hidden="true" />
        </div>
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">Manual takeover requested</h3>
            {timeoutSeconds !== undefined && (
              <span className="font-mono text-xs text-text-muted">
                {timeoutSeconds}s limit
              </span>
            )}
          </div>
          <p className="text-xs text-text-muted">{reason}</p>
          {url && (
            <div className="flex items-center gap-1.5 truncate rounded bg-bg/70 px-2 py-1 font-mono text-[11px] text-text-muted">
              <Globe className="h-3 w-3 shrink-0" aria-hidden="true" />
              <span className="truncate">{url}</span>
            </div>
          )}
          <div className="flex items-center gap-2 pt-1.5">
            <Button
              variant="primary"
              size="sm"
              loading={loading}
              onClick={() => void onAccept()}
            >
              Take Over Browser
            </Button>
            {onDecline && (
              <Button
                variant="ghost"
                size="sm"
                disabled={loading}
                onClick={() => void onDecline()}
              >
                Decline
              </Button>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
