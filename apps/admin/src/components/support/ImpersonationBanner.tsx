"use client";

import React from "react";

export interface ImpersonationBannerProps {
  readonly active: boolean;
  readonly targetUserId: string;
  readonly reason: string;
  readonly remainingSeconds: number;
  readonly onEndSession: () => void;
}

function formatTtl(seconds: number): string {
  const clamped = Math.max(0, Math.floor(seconds));
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${mins}m ${String(secs).padStart(2, "0")}s`;
}

/**
 * Non-dismissible warning banner shown for the entire duration of an active
 * support impersonation session, displaying the remaining TTL.
 */
export function ImpersonationBanner({
  active,
  targetUserId,
  reason,
  remainingSeconds,
  onEndSession,
}: ImpersonationBannerProps) {
  if (!active || remainingSeconds <= 0) {
    return null;
  }

  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-wrap items-center justify-between gap-3 rounded border border-amber-500 bg-amber-50 px-4 py-2.5 text-xs text-amber-950"
    >
      <div className="space-y-0.5">
        <p className="font-semibold">
          Impersonating user {targetUserId} · Remaining TTL: {formatTtl(remainingSeconds)}
        </p>
        <p className="text-amber-900">Audit reason: {reason}</p>
      </div>
      <button
        type="button"
        onClick={onEndSession}
        className="rounded bg-amber-900 px-3 py-1 font-medium text-white hover:bg-amber-800"
      >
        End Session
      </button>
    </div>
  );
}
