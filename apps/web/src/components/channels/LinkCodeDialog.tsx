/**
 * Short-lived one-time account link code dialog component.
 */

"use client";

import { Clock, Copy, KeyRound } from "lucide-react";

import { Button } from "@/components/ui/Button";

export interface LinkCodeDialogProps {
  readonly open: boolean;
  readonly channelLabel: string;
  readonly code: string;
  readonly remainingSeconds: number;
  readonly onRegenerate: () => void;
  readonly onClose: () => void;
}

/** Displays a time-limited one-time code for linking an external chat account. */
export function LinkCodeDialog({
  open,
  channelLabel,
  code,
  remainingSeconds,
  onRegenerate,
  onClose,
}: LinkCodeDialogProps) {
  if (!open) return null;

  const isExpired = remainingSeconds <= 0;

  return (
    <div
      role="dialog"
      aria-label={`Link ${channelLabel}`}
      className="rounded-lg border border-border bg-surface p-5 shadow-md"
    >
      <div className="flex items-center gap-2">
        <KeyRound className="h-4 w-4 text-text-muted" aria-hidden="true" />
        <h3 className="text-sm font-semibold text-text">
          Link {channelLabel} Account
        </h3>
      </div>

      <p className="mt-2 text-xs text-text-muted">
        Send <code>/link {code}</code> in {channelLabel} before the code expires.
      </p>

      <div className="mt-3 flex items-center justify-between rounded-md border border-border bg-surface-muted px-3 py-2">
        <span
          data-testid="link-code-value"
          className={`font-mono text-base font-semibold ${
            isExpired ? "line-through text-text-muted" : "text-text"
          }`}
        >
          {code}
        </span>
        <span className="flex items-center gap-1 text-xs text-text-muted">
          <Clock className="h-3.5 w-3.5" aria-hidden="true" />
          {isExpired ? "Expired" : `${remainingSeconds}s`}
        </span>
      </div>

      <div className="mt-4 flex items-center justify-end gap-2">
        <Button size="sm" variant="ghost" onClick={onClose}>
          Close
        </Button>
        {isExpired ? (
          <Button size="sm" onClick={onRegenerate}>
            Generate new code
          </Button>
        ) : (
          <Button
            size="sm"
            leftIcon={<Copy className="h-3.5 w-3.5" />}
            onClick={() => void navigator.clipboard?.writeText(`/link ${code}`)}
          >
            Copy command
          </Button>
        )}
      </div>
    </div>
  );
}
