/**
 * Live GUI stream viewer (noVNC / WebRTC) with click/action overlay and reconnect controls.
 */

"use client";

import type { ReactNode } from "react";

import { ActionOverlay, type GuiActionMarker } from "./ActionOverlay";

export type GuiConnectionStatus =
  | "disconnected"
  | "connecting"
  | "connected"
  | "reconnecting"
  | "error";

export interface GuiViewerProps {
  readonly sessionId: string;
  readonly streamUrl: string | null;
  readonly status: GuiConnectionStatus;
  readonly transport?: "webrtc" | "novnc";
  readonly lastAction?: GuiActionMarker | null;
  readonly masked?: boolean;
  readonly onConnect?: () => void;
  readonly onDisconnect?: () => void;
  readonly onReconnect?: () => void;
  readonly children?: ReactNode;
}

const STATUS_LABELS: Record<GuiConnectionStatus, string> = {
  disconnected: "Disconnected",
  connecting: "Connecting...",
  connected: "Live",
  reconnecting: "Reconnecting...",
  error: "Connection Error",
};

/** Renders live GUI viewport with transport badge, reconnect controls, and action overlay. */
export function GuiViewer({
  sessionId,
  streamUrl,
  status,
  transport = "webrtc",
  lastAction = null,
  masked = false,
  onConnect,
  onDisconnect,
  onReconnect,
  children,
}: GuiViewerProps) {
  return (
    <section
      aria-label="Live GUI Viewer"
      data-session-id={sessionId}
      className="relative flex flex-col overflow-hidden rounded-lg border border-border bg-surface"
    >
      <header className="flex items-center justify-between border-b border-border px-3 py-2 text-xs">
        <div className="flex items-center gap-2">
          <span className="font-semibold uppercase tracking-wide text-text-muted">
            {transport}
          </span>
          <span
            data-testid="gui-connection-status"
            className="rounded px-2 py-0.5 font-medium"
          >
            {STATUS_LABELS[status]}
          </span>
        </div>
        <div className="flex items-center gap-2">
          {status === "connected" ? (
            <button
              type="button"
              onClick={onDisconnect}
              className="rounded border border-border px-2 py-1 text-xs hover:bg-surface-hover"
            >
              Disconnect
            </button>
          ) : (
            <button
              type="button"
              onClick={status === "disconnected" ? onConnect : onReconnect}
              className="rounded bg-primary px-2 py-1 text-xs text-white"
            >
              {status === "disconnected" ? "Connect" : "Reconnect"}
            </button>
          )}
        </div>
      </header>

      <div className="relative aspect-video w-full bg-black/90">
        {streamUrl && status === "connected" ? (
          <iframe
            title={`GUI Stream ${sessionId}`}
            src={streamUrl}
            className="h-full w-full border-0"
          />
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-text-muted">
            {status === "disconnected"
              ? "Stream disconnected"
              : STATUS_LABELS[status]}
          </div>
        )}

        {masked ? (
          <div
            data-testid="gui-privacy-mask"
            className="absolute inset-0 flex items-center justify-center bg-black/80 text-sm font-medium text-white"
          >
            Sensitive input masked
          </div>
        ) : null}

        {lastAction ? <ActionOverlay action={lastAction} /> : null}
        {children}
      </div>
    </section>
  );
}
