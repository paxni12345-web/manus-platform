/**
 * Human takeover control bar with Pause, Take Over, Resume, and reason badge.
 */

"use client";

export type GuiTakeoverReason = "captcha" | "otp" | "login" | "payment" | "manual";

export interface TakeoverBarProps {
  readonly state:
    | "starting"
    | "running"
    | "awaiting_approval"
    | "takeover_active"
    | "completed"
    | "failed"
    | "stopped";
  readonly reason?: GuiTakeoverReason | null;
  readonly isBusy?: boolean;
  readonly onPause?: () => void;
  readonly onTakeover?: () => void;
  readonly onResume?: () => void;
}

const REASON_LABELS: Record<GuiTakeoverReason, string> = {
  captcha: "CAPTCHA verification required",
  otp: "One-time password (OTP) required",
  login: "Login credentials required",
  payment: "Payment confirmation required",
  manual: "Manual operator control",
};

/** Renders takeover state controls allowing human operator to claim or release control. */
export function TakeoverBar({
  state,
  reason = null,
  isBusy = false,
  onPause,
  onTakeover,
  onResume,
}: TakeoverBarProps) {
  const isTerminal =
    state === "completed" || state === "failed" || state === "stopped";
  const isTakeover = state === "takeover_active";
  const isPaused = state === "awaiting_approval";

  return (
    <div
      role="region"
      aria-label="Takeover Controls"
      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface px-4 py-2.5 text-sm"
    >
      <div className="flex items-center gap-2">
        <span data-testid="takeover-state" className="font-medium">
          {isTakeover
            ? "Human Control Active"
            : isPaused
              ? "Agent Paused"
              : "Agent Running"}
        </span>
        {reason ? (
          <span
            data-testid="takeover-reason"
            className="rounded bg-amber-500/15 px-2 py-0.5 text-xs font-medium text-amber-700"
          >
            {REASON_LABELS[reason]}
          </span>
        ) : null}
      </div>

      <div className="flex items-center gap-2">
        {!isTakeover && !isPaused ? (
          <button
            type="button"
            disabled={isBusy || isTerminal}
            onClick={onPause}
            className="rounded border border-border px-3 py-1.5 text-xs font-medium disabled:opacity-50"
          >
            Pause
          </button>
        ) : null}

        {!isTakeover ? (
          <button
            type="button"
            disabled={isBusy || isTerminal}
            onClick={onTakeover}
            className="rounded bg-amber-600 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
          >
            Take Over
          </button>
        ) : (
          <button
            type="button"
            disabled={isBusy || isTerminal}
            onClick={onResume}
            className="rounded bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-50"
          >
            Return Control to Agent
          </button>
        )}
      </div>
    </div>
  );
}
