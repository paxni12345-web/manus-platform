/**
 * Accessible safety banner announcing awaiting-confirmation pauses and screen masking.
 */

"use client";

export interface SafetyBannerProps {
  readonly visible: boolean;
  readonly reason: "awaiting_approval" | "masked" | "takeover_required";
  readonly detail?: string;
  readonly onAcknowledge?: () => void;
}

const MESSAGES: Record<SafetyBannerProps["reason"], string> = {
  awaiting_approval: "Agent paused and awaiting your confirmation before proceeding.",
  masked: "Sensitive screen region is masked for privacy protection.",
  takeover_required: "Human takeover required to complete sensitive input.",
};

/** Announces GUI safety pauses and privacy masking via an aria-live polite/assertive region. */
export function SafetyBanner({
  visible,
  reason,
  detail,
  onAcknowledge,
}: SafetyBannerProps) {
  if (!visible) {
    return null;
  }

  return (
    <div
      role="status"
      aria-live={reason === "takeover_required" ? "assertive" : "polite"}
      aria-atomic="true"
      data-testid="gui-safety-banner"
      className="flex items-center justify-between gap-3 rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-900 dark:text-amber-200"
    >
      <div className="flex flex-col gap-0.5">
        <span className="font-semibold">{MESSAGES[reason]}</span>
        {detail ? <span className="opacity-85">{detail}</span> : null}
      </div>
      {onAcknowledge ? (
        <button
          type="button"
          onClick={onAcknowledge}
          className="rounded border border-amber-600/40 px-2.5 py-1 font-medium"
        >
          Acknowledge
        </button>
      ) : null}
    </div>
  );
}
