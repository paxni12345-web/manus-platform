/**
 * Live VNC / browser frame viewer with read-only input blocking for takeover sessions.
 *
 * Purpose: Render remote browser frames and forward pointer/keyboard events only when interactive.
 * Constraints: Zero `any`, <= 280 LOC, blocks all input events when `readOnly` is true.
 */

"use client";

import { clsx } from "clsx";
import { Lock, Monitor, Wifi, WifiOff } from "lucide-react";
import type { KeyboardEvent, MouseEvent, WheelEvent } from "react";
import { twMerge } from "tailwind-merge";

import type { TakeoverFrameMessage, TakeoverInputEvent } from "@/lib/takeover-socket";

export interface VncViewerProps {
  readonly frame?: TakeoverFrameMessage | null;
  readonly frameSrc?: string;
  readonly connected?: boolean;
  readonly readOnly?: boolean;
  readonly onInput?: (event: TakeoverInputEvent) => void;
  readonly className?: string;
}

function getRelativeCoords(event: MouseEvent<HTMLDivElement>): { x: number; y: number } {
  const rect = event.currentTarget.getBoundingClientRect();
  const x = Math.max(0, Math.round(event.clientX - rect.left));
  const y = Math.max(0, Math.round(event.clientY - rect.top));
  return { x, y };
}

/** Remote browser VNC viewport that blocks input events in readOnly mode. */
export function VncViewer({
  frame,
  frameSrc,
  connected = false,
  readOnly = false,
  onInput,
  className,
}: VncViewerProps) {
  const resolvedSrc = frame?.data ?? frameSrc;

  const emitInput = (evt: TakeoverInputEvent): void => {
    if (readOnly || !onInput) return;
    onInput(evt);
  };

  const handleMouseMove = (e: MouseEvent<HTMLDivElement>): void => {
    if (readOnly) return;
    const { x, y } = getRelativeCoords(e);
    emitInput({ type: "mousemove", x, y });
  };

  const handleClick = (e: MouseEvent<HTMLDivElement>): void => {
    if (readOnly) return;
    const { x, y } = getRelativeCoords(e);
    const button = e.button === 2 ? "right" : e.button === 1 ? "middle" : "left";
    emitInput({ type: "click", x, y, button });
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLDivElement>): void => {
    if (readOnly) return;
    emitInput({ type: "keydown", key: e.key });
  };

  const handleKeyUp = (e: KeyboardEvent<HTMLDivElement>): void => {
    if (readOnly) return;
    emitInput({ type: "keyup", key: e.key });
  };

  const handleWheel = (e: WheelEvent<HTMLDivElement>): void => {
    if (readOnly) return;
    emitInput({ type: "scroll", deltaX: e.deltaX, deltaY: e.deltaY });
  };

  return (
    <div
      className={twMerge(
        clsx(
          "flex flex-col overflow-hidden rounded-xl border border-border bg-surface text-text shadow-panel",
          className,
        ),
      )}
    >
      <div className="flex items-center justify-between gap-2 border-b border-border bg-surface-elevated px-3 py-2 text-xs">
        <div className="flex items-center gap-2">
          {connected ? (
            <Wifi className="h-3.5 w-3.5 text-success" aria-hidden="true" />
          ) : (
            <WifiOff className="h-3.5 w-3.5 text-text-muted" aria-hidden="true" />
          )}
          <span className="font-medium">
            {connected ? "Live session" : "Disconnected"}
          </span>
        </div>
        {readOnly && (
          <span className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-2 py-0.5 text-[11px] font-medium text-text-muted">
            <Lock className="h-3 w-3" aria-hidden="true" />
            Read-only
          </span>
        )}
      </div>

      {/* eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions -- VNC viewport intentionally captures pointer/keyboard input under role="application". */}
      <div
        role="application"
        aria-label={readOnly ? "Remote browser viewport (read-only)" : "Remote browser viewport"}
        aria-disabled={readOnly}
        data-readonly={readOnly ? "true" : "false"}
        tabIndex={readOnly ? -1 : 0}
        data-testid="vnc-viewport"
        onMouseMove={handleMouseMove}
        onClick={handleClick}
        onKeyDown={handleKeyDown}
        onKeyUp={handleKeyUp}
        onWheel={handleWheel}
        className={clsx(
          "relative flex min-h-[240px] w-full items-center justify-center bg-slate-950 focus:outline-none focus:ring-2 focus:ring-primary",
          readOnly ? "cursor-not-allowed" : "cursor-crosshair",
        )}
      >
        {resolvedSrc ? (
          // eslint-disable-next-line @next/next/no-img-element -- live base64/blob VNC stream frame
          <img
            src={resolvedSrc}
            alt="Remote browser frame"
            draggable={false}
            className="max-h-[480px] w-full object-contain select-none"
          />
        ) : (
          <div className="flex flex-col items-center gap-2 text-xs text-slate-400">
            <Monitor className="h-8 w-8 opacity-60" aria-hidden="true" />
            <span>Waiting for browser frame...</span>
          </div>
        )}
      </div>
    </div>
  );
}
