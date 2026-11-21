/**
 * Live browser takeover hook backed by apiClient.request and TakeoverSocketClient.
 *
 * Purpose: Start/release interactive browser takeover sessions, stream frames, and forward throttled input.
 */

"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { apiClient, type ApiClientError } from "@/lib/api-client";
import {
  TakeoverSocketClient,
  type TakeoverFrameMessage,
  type TakeoverInputEvent,
} from "@/lib/takeover-socket";

export interface TakeoverSessionResponse {
  readonly session_id: string;
  readonly ws_url: string;
  readonly expires_at?: string | null;
}

export interface UseTakeoverOptions {
  readonly minIntervalMs?: number;
  readonly WebSocketImpl?: typeof WebSocket;
}

export interface UseTakeoverResult {
  readonly active: boolean;
  readonly connected: boolean;
  readonly isStarting: boolean;
  readonly isReleasing: boolean;
  readonly sessionId: string | null;
  readonly frame: TakeoverFrameMessage | null;
  readonly error: ApiClientError | Error | null;
  readonly startTakeover: () => Promise<TakeoverSessionResponse | null>;
  readonly releaseTakeover: () => Promise<void>;
  readonly sendInput: (input: TakeoverInputEvent, nowMs?: number) => boolean;
}

const enc = encodeURIComponent;

/** Manage interactive browser takeover lifecycle and WebSocket frame/input streaming. */
export function useTakeover(
  taskId: string | null | undefined,
  options: UseTakeoverOptions = {},
): UseTakeoverResult {
  const { minIntervalMs = 16, WebSocketImpl } = options;
  const [active, setActive] = useState(false);
  const [connected, setConnected] = useState(false);
  const [isStarting, setIsStarting] = useState(false);
  const [isReleasing, setIsReleasing] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [frame, setFrame] = useState<TakeoverFrameMessage | null>(null);
  const [error, setError] = useState<ApiClientError | Error | null>(null);

  const socketRef = useRef<TakeoverSocketClient | null>(null);

  const disconnectSocket = useCallback(() => {
    if (socketRef.current) {
      socketRef.current.disconnect();
      socketRef.current = null;
    }
    setConnected(false);
  }, []);

  useEffect(() => {
    return () => {
      disconnectSocket();
    };
  }, [disconnectSocket, taskId]);

  const startTakeover = useCallback(async (): Promise<TakeoverSessionResponse | null> => {
    if (!taskId) return null;
    setIsStarting(true);
    setError(null);
    try {
      const session = await apiClient.request<TakeoverSessionResponse>(
        `/v1/tasks/${enc(taskId)}/takeover/start`,
        { method: "POST" },
      );
      disconnectSocket();
      const client = new TakeoverSocketClient({
        url: session.ws_url,
        minIntervalMs,
        WebSocketImpl,
        onFrame: (nextFrame) => setFrame(nextFrame),
        onStatusChange: (isConn) => setConnected(isConn),
        onError: () => setError(new Error("Takeover WebSocket error")),
      });
      socketRef.current = client;
      client.connect();
      setSessionId(session.session_id);
      setActive(true);
      return session;
    } catch (err) {
      setError(err instanceof Error ? err : new Error("Failed to start takeover"));
      return null;
    } finally {
      setIsStarting(false);
    }
  }, [WebSocketImpl, disconnectSocket, minIntervalMs, taskId]);

  const releaseTakeover = useCallback(async (): Promise<void> => {
    if (!taskId) return;
    setIsReleasing(true);
    setError(null);
    try {
      await apiClient.request<void>(`/v1/tasks/${enc(taskId)}/takeover/release`, {
        method: "POST",
      });
    } catch (err) {
      setError(err instanceof Error ? err : new Error("Failed to release takeover"));
    } finally {
      disconnectSocket();
      setActive(false);
      setSessionId(null);
      setIsReleasing(false);
    }
  }, [disconnectSocket, taskId]);

  const sendInput = useCallback(
    (input: TakeoverInputEvent, nowMs?: number): boolean => {
      return socketRef.current?.sendInput(input, nowMs) ?? false;
    },
    [],
  );

  return {
    active,
    connected,
    isStarting,
    isReleasing,
    sessionId,
    frame,
    error,
    startTakeover,
    releaseTakeover,
    sendInput,
  };
}
