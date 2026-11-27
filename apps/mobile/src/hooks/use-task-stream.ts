/**
 * SSE task event stream hook using react-native-sse with reconnect, Last-Event-ID, and seq dedupe.
 */

import { EVENT_TYPES, TERMINAL_TASK_STATUSES, type AnyEvent, type EventType } from "@agent/contracts";
import { useCallback, useEffect, useRef, useState } from "react";
import EventSource from "react-native-sse";

import { getApiBaseUrl } from "@/lib/api-client";
import {
  applyTaskEvent,
  createInitialTaskExecutionState,
  type TaskExecutionState,
} from "@/lib/event-reducer";
import { getMemoryAccessToken } from "@/lib/secure-store";

export type StreamConnectionStatus = "idle" | "connecting" | "open" | "reconnecting" | "closed" | "error";

export interface SseSourceLike {
  addEventListener(type: string, listener: (event: { data?: string | null; lastEventId?: string | null }) => void): void;
  close(): void;
}

export type EventSourceFactory = (
  url: string,
  options: { headers: Record<string, string> },
) => SseSourceLike;

export interface UseTaskStreamOptions {
  readonly taskId: string | null | undefined;
  readonly enabled?: boolean;
  readonly baseUrl?: string;
  readonly getToken?: () => string | null;
  readonly initialLastSeq?: number;
  readonly reconnectBaseMs?: number;
  readonly maxReconnectMs?: number;
  readonly createEventSource?: EventSourceFactory;
}

export interface UseTaskStreamResult {
  readonly state: TaskExecutionState;
  readonly connectionStatus: StreamConnectionStatus;
  readonly error: string | null;
  readonly reconnect: () => void;
}

const defaultEventSourceFactory: EventSourceFactory = (url, options) =>
  new EventSource<EventType>(url, { headers: options.headers }) as unknown as SseSourceLike;

export function useTaskStream({
  taskId,
  enabled = true,
  baseUrl,
  getToken = getMemoryAccessToken,
  initialLastSeq = 0,
  reconnectBaseMs = 1000,
  maxReconnectMs = 30_000,
  createEventSource = defaultEventSourceFactory,
}: UseTaskStreamOptions): UseTaskStreamResult {
  const [state, setState] = useState<TaskExecutionState>(() =>
    createInitialTaskExecutionState(taskId ?? null),
  );
  const [connectionStatus, setConnectionStatus] = useState<StreamConnectionStatus>("idle");
  const [error, setError] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);

  const lastSeqRef = useRef<number>(initialLastSeq);
  const attemptRef = useRef<number>(0);
  const terminalRef = useRef<boolean>(false);
  const getTokenRef = useRef(getToken);
  const createEventSourceRef = useRef(createEventSource);
  getTokenRef.current = getToken;
  createEventSourceRef.current = createEventSource;

  const reconnect = useCallback(() => {
    attemptRef.current = 0;
    setError(null);
    setNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!taskId || !enabled) {
      setConnectionStatus("idle");
      return;
    }

    let disposed = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let source: SseSourceLike | null = null;
    terminalRef.current = false;

    const connect = (isReconnect: boolean) => {
      if (disposed || terminalRef.current) return;
      setConnectionStatus(isReconnect ? "reconnecting" : "connecting");

      const resolvedBase = (baseUrl ?? getApiBaseUrl()).replace(/\/+$/, "");
      const url = `${resolvedBase}/v1/tasks/${encodeURIComponent(taskId)}/events`;
      const headers: Record<string, string> = { Accept: "text/event-stream" };
      const token = getTokenRef.current();
      if (token) headers.Authorization = `Bearer ${token}`;
      if (lastSeqRef.current > 0) headers["Last-Event-ID"] = String(lastSeqRef.current);

      source = createEventSourceRef.current(url, { headers });

      source.addEventListener("open", () => {
        if (disposed) return;
        attemptRef.current = 0;
        setError(null);
        setConnectionStatus("open");
      });

      const handleEventPayload = (ev: { data?: string | null; lastEventId?: string | null }) => {
        if (disposed || !ev.data) return;
        try {
          const parsed = JSON.parse(ev.data) as AnyEvent;
          if (typeof parsed.seq !== "number" || typeof parsed.type !== "string") return;
          lastSeqRef.current = Math.max(lastSeqRef.current, parsed.seq);
          setState((prev) => {
            const next = applyTaskEvent(prev, parsed);
            if (TERMINAL_TASK_STATUSES.includes(next.status)) {
              terminalRef.current = true;
              source?.close();
              setConnectionStatus("closed");
            }
            return next;
          });
        } catch {
          // Ignore malformed keepalive or partial frames.
        }
      };

      for (const eventType of EVENT_TYPES) {
        source.addEventListener(eventType, handleEventPayload);
      }
      source.addEventListener("message", handleEventPayload);

      source.addEventListener("error", () => {
        if (disposed || terminalRef.current) return;
        source?.close();
        setConnectionStatus("error");
        setError("Stream disconnected");
        const delay = Math.min(reconnectBaseMs * 2 ** attemptRef.current, maxReconnectMs);
        attemptRef.current += 1;
        retryTimer = setTimeout(() => connect(true), delay);
      });
    };

    connect(false);

    return () => {
      disposed = true;
      if (retryTimer) clearTimeout(retryTimer);
      source?.close();
    };
  }, [taskId, enabled, baseUrl, reconnectBaseMs, maxReconnectMs, nonce]);

  return { state, connectionStatus, error, reconnect };
}
