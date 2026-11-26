/**
 * React hook managing GUI session state, stream token/reconnects, takeover, and deduplicated events.
 */

"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { GuiActionMarker } from "@/components/gui/ActionOverlay";
import type { GuiConnectionStatus } from "@/components/gui/GuiViewer";
import type { GuiTimelineStep } from "@/components/gui/StepTimeline";
import type { GuiTakeoverReason, TakeoverBarProps } from "@/components/gui/TakeoverBar";
import { apiClient } from "@/lib/api-client";

export interface GuiSessionDetail {
  readonly id: string;
  readonly task_id: string;
  readonly env_kind: string;
  readonly state: TakeoverBarProps["state"];
  readonly takeover_reason?: GuiTakeoverReason | null;
  readonly steps?: readonly GuiTimelineStep[];
}

export interface GuiStreamTokenResponse {
  readonly session_id: string;
  readonly token: string;
  readonly expires_at: string;
  readonly stream_url: string;
}

export interface GuiStreamEvent {
  readonly event_id: string;
  readonly step?: GuiTimelineStep;
  readonly action?: GuiActionMarker;
  readonly state?: TakeoverBarProps["state"];
  readonly takeover_reason?: GuiTakeoverReason | null;
}

export interface UseGuiSessionResult {
  readonly session: GuiSessionDetail | null;
  readonly steps: readonly GuiTimelineStep[];
  readonly lastAction: GuiActionMarker | null;
  readonly connectionStatus: GuiConnectionStatus;
  readonly streamUrl: string | null;
  readonly error: string | null;
  readonly connect: () => Promise<void>;
  readonly disconnect: () => void;
  readonly reconnect: () => Promise<void>;
  readonly triggerTakeover: (
    action: "takeover" | "pause" | "resume",
    reason?: GuiTakeoverReason,
  ) => Promise<void>;
  readonly ingestEvent: (event: GuiStreamEvent) => void;
}

/** Manages GUI session lifecycle, stream token connection, takeover, and event deduplication. */
export function useGuiSession(sessionId: string): UseGuiSessionResult {
  const [session, setSession] = useState<GuiSessionDetail | null>(null);
  const [steps, setSteps] = useState<GuiTimelineStep[]>([]);
  const [lastAction, setLastAction] = useState<GuiActionMarker | null>(null);
  const [connectionStatus, setConnectionStatus] =
    useState<GuiConnectionStatus>("disconnected");
  const [streamUrl, setStreamUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const seenEventIdsRef = useRef<Set<string>>(new Set());

  const ingestEvent = useCallback((event: GuiStreamEvent) => {
    if (seenEventIdsRef.current.has(event.event_id)) {
      return;
    }
    seenEventIdsRef.current.add(event.event_id);

    if (event.step) {
      const nextStep = event.step;
      setSteps((prev) =>
        prev.some((s) => s.stepIndex === nextStep.stepIndex) ? prev : [...prev, nextStep],
      );
    }
    if (event.action) {
      setLastAction(event.action);
    }
    if (event.state) {
      setSession((prev) =>
        prev
          ? {
              ...prev,
              state: event.state ?? prev.state,
              takeover_reason: event.takeover_reason ?? prev.takeover_reason,
            }
          : prev,
      );
    }
  }, []);

  const connect = useCallback(async () => {
    if (!sessionId) return;
    setConnectionStatus("connecting");
    setError(null);
    try {
      const detail = await apiClient.request<GuiSessionDetail>(
        `/gui-sessions/${encodeURIComponent(sessionId)}`,
      );
      setSession(detail);
      if (detail.steps && detail.steps.length > 0) {
        const fetched = detail.steps;
        setSteps((prev) => {
          const seen = new Set(prev.map((s) => s.stepIndex));
          const merged = [...prev];
          for (const item of fetched) {
            if (!seen.has(item.stepIndex)) {
              merged.push(item);
            }
          }
          return merged;
        });
      }
      const tokenResp = await apiClient.request<GuiStreamTokenResponse>(
        `/gui-sessions/${encodeURIComponent(sessionId)}/stream-token`,
        { method: "POST" },
      );
      setStreamUrl(tokenResp.stream_url);
      setConnectionStatus("connected");
    } catch (err) {
      setConnectionStatus("error");
      setError(err instanceof Error ? err.message : "Failed to connect GUI stream");
    }
  }, [sessionId]);

  const disconnect = useCallback(() => {
    setStreamUrl(null);
    setConnectionStatus("disconnected");
  }, []);

  const reconnect = useCallback(async () => {
    setConnectionStatus("reconnecting");
    await connect();
  }, [connect]);

  const triggerTakeover = useCallback(
    async (
      action: "takeover" | "pause" | "resume",
      reason: GuiTakeoverReason = "manual",
    ) => {
      if (!sessionId) return;
      try {
        const updated = await apiClient.request<GuiSessionDetail>(
          `/gui-sessions/${encodeURIComponent(sessionId)}/takeover`,
          { method: "POST", body: { action, reason } },
        );
        setSession(updated);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Takeover request failed");
      }
    },
    [sessionId],
  );

  useEffect(() => {
    seenEventIdsRef.current.clear();
  }, [sessionId]);

  return {
    session,
    steps,
    lastAction,
    connectionStatus,
    streamUrl,
    error,
    connect,
    disconnect,
    reconnect,
    triggerTakeover,
    ingestEvent,
  };
}
