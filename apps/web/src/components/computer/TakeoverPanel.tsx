/**
 * Interactive takeover control panel with take/release control toggle and countdown timer.
 *
 * Purpose: Manage human-in-the-loop browser control acquisition, countdown, and release.
 * Constraints: Zero `any`, <= 280 LOC, Tailwind + `@/components/ui/Button`.
 */

"use client";

import { clsx } from "clsx";
import { Clock, Hand, LogOut } from "lucide-react";
import { useEffect, useState } from "react";
import { twMerge } from "tailwind-merge";

import { VncViewer } from "@/components/computer/VncViewer";
import { Button } from "@/components/ui/Button";
import type { TakeoverFrameMessage, TakeoverInputEvent } from "@/lib/takeover-socket";

export interface TakeoverPanelProps {
  readonly taskId?: string;
  readonly reason?: string | null;
  readonly durationSeconds?: number;
  readonly initialControlling?: boolean;
  readonly frame?: TakeoverFrameMessage | null;
  readonly connected?: boolean;
  readonly onTakeControl?: () => void | Promise<void>;
  readonly onReleaseControl?: () => void | Promise<void>;
  readonly onTimeout?: () => void;
  readonly onInput?: (event: TakeoverInputEvent) => void;
  readonly className?: string;
}

function formatCountdown(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

/** Control panel for acquiring/releasing browser takeover with live countdown timer. */
export function TakeoverPanel({
  taskId,
  reason,
  durationSeconds = 300,
  initialControlling = false,
  frame = null,
  connected = false,
  onTakeControl,
  onReleaseControl,
  onTimeout,
  onInput,
  className,
}: TakeoverPanelProps) {
  const [controlling, setControlling] = useState(initialControlling);
  const [released, setReleased] = useState(false);
  const [remainingSeconds, setRemainingSeconds] = useState(durationSeconds);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!controlling) return;

    const timer = setInterval(() => {
      setRemainingSeconds((prev) => {
        if (prev <= 1) {
          clearInterval(timer);
          setControlling(false);
          onTimeout?.();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [controlling, onTimeout]);

  const handleTake = async (): Promise<void> => {
    if (busy) return;
    setBusy(true);
    try {
      await onTakeControl?.();
      setReleased(false);
      setRemainingSeconds(durationSeconds);
      setControlling(true);
    } finally {
      setBusy(false);
    }
  };

  const handleRelease = async (): Promise<void> => {
    if (busy) return;
    setBusy(true);
    try {
      await onReleaseControl?.();
      setControlling(false);
      setReleased(true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section
      aria-label="Takeover control panel"
      data-task-id={taskId}
      className={twMerge(
        clsx(
          "flex flex-col gap-3 rounded-xl border border-border bg-surface p-4 text-text shadow-panel",
          className,
        ),
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 space-y-0.5">
          <h2 className="text-sm font-semibold">
            {controlling ? "Interactive Control Active" : "Browser Takeover"}
          </h2>
          {reason && (
            <p className="text-xs text-text-muted">{reason}</p>
          )}
        </div>

        <div className="flex items-center gap-3">
          <div
            aria-label="Takeover countdown"
            className={clsx(
              "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 font-mono text-xs font-semibold",
              controlling && remainingSeconds <= 30
                ? "border-warning/50 bg-warning/10 text-warning"
                : "border-border bg-surface-elevated text-text",
            )}
          >
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{formatCountdown(remainingSeconds)}</span>
          </div>

          {controlling ? (
            <Button
              variant="secondary"
              size="sm"
              loading={busy}
              leftIcon={<LogOut className="h-3.5 w-3.5" />}
              onClick={() => void handleRelease()}
            >
              Release Control
            </Button>
          ) : (
            <Button
              variant="primary"
              size="sm"
              loading={busy}
              leftIcon={<Hand className="h-3.5 w-3.5" />}
              onClick={() => void handleTake()}
            >
              Take Control
            </Button>
          )}
        </div>
      </div>

      {released && !controlling && (
        <p role="status" className="text-xs font-medium text-success">
          Control released — agent resumed.
        </p>
      )}

      <VncViewer
        frame={frame}
        connected={connected}
        readOnly={!controlling}
        onInput={onInput}
      />
    </section>
  );
}
