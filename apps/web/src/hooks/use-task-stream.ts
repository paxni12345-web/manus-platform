/**
 * React hook managing live SSE task event streaming with exponential backoff and Last-Event-ID resume.
 *
 * Purpose: Connect GET /v1/tasks/{id}/events to task-store cleanly without duplicate or dropped events.
 * Constraints: Zero `any`, aborts cleanly on unmount/terminal status, strict LOC < 210.
 */

"use client";

import { TERMINAL_TASK_STATUSES, type AnyEvent, type EventType } from "@agent/contracts";
import { useCallback, useEffect, useRef, useState } from "react";

import { apiClient } from "@/lib/api-client";
import { getAccessToken, setAccessToken } from "@/lib/auth";
import { SseHttpError, streamSseEvents } from "@/lib/sse-client";
import { useTaskStore } from "@/stores/task-store";

const TERMINAL_EVENT_TYPES: ReadonlySet<EventType | string> = new Set([
  "task_done",
  "task_failed",
  "task_cancelled",
]);

const DEFAULT_BASE_DELAY_MS = 500;
const DEFAULT_MAX_DELAY_MS = 15_000;
const DEFAULT_MAX_RETRIES = 10;

export interface UseTaskStreamOptions {
  readonly enabled?: boolean;
  readonly baseUrl?: string;
  readonly baseDelayMs?: number;
  readonly maxDelayMs?: number;
  readonly maxRetries?: number;
  readonly fetchImpl?: typeof fetch;
  readonly getToken?: () => string | null;
  readonly onEvent?: (event: AnyEvent) => void;
}

export interface UseTaskStreamResult {
  readonly isStreaming: boolean;
  readonly reconnectAttempt: number;
  readonly lastSeq: number;
  readonly error: string | null;
  readonly reconnect: () => void;
}

function resolveStreamUrl(taskId: string, baseUrlProp?: string): string {
  const rawBase = baseUrlProp ?? process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  const normalizedBase = rawBase.replace(/\/+$/, "");
  return `${normalizedBase}/v1/tasks/${encodeURIComponent(taskId)}/events`;
}

function computeBackoffDelay(attempt: number, baseMs: number, maxMs: number): number {
  return Math.min(maxMs, baseMs * 2 ** Math.max(0, attempt));
}

function sleepWithAbort(delayMs: number, signal: AbortSignal): Promise<void> {
  if (signal.aborted) return Promise.resolve();
  return new Promise((resolve) => {
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, delayMs);
    const onAbort = () => {
      clearTimeout(timer);
      resolve();
    };
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

/** Subscribe to a task SSE stream with automatic backoff reconnect, Last-Event-ID, and seq dedupe. */
export function useTaskStream(
  taskId: string | null | undefined,
  options: UseTaskStreamOptions = {},
): UseTaskStreamResult {
  const {
    enabled = true,
    baseUrl,
    baseDelayMs = DEFAULT_BASE_DELAY_MS,
    maxDelayMs = DEFAULT_MAX_DELAY_MS,
    maxRetries = DEFAULT_MAX_RETRIES,
    fetchImpl,
    getToken = getAccessToken,
    onEvent,
  } = options;

  const [reconnectAttempt, setReconnectAttempt] = useState(0);
  const [lastSeq, setLastSeq] = useState(0);
  const [nonce, setNonce] = useState(0);

  const isStreaming = useTaskStore((state) => state.isStreaming);
  const streamError = useTaskStore((state) => state.streamError);
  const onEventRef = useRef(onEvent);
  const fetchRef = useRef(fetchImpl);
  const getTokenRef = useRef(getToken);
  onEventRef.current = onEvent;
  fetchRef.current = fetchImpl;
  getTokenRef.current = getToken;

  const reconnect = useCallback(() => {
    setNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (!taskId || !enabled) {
      useTaskStore.getState().setStreaming(false, null);
      return;
    }

    const storeExecution = useTaskStore.getState().execution;
    if (
      storeExecution.taskId === taskId &&
      TERMINAL_TASK_STATUSES.includes(storeExecution.status)
    ) {
      useTaskStore.getState().setStreaming(false, null);
      return;
    }

    const seenSeqs = new Set<number>();
    let currentLastSeq = 0;
    if (storeExecution.taskId === taskId) {
      currentLastSeq = storeExecution.lastSeq;
      for (const rawSeq of Object.keys(storeExecution.seenSeqs)) {
        const parsed = Number(rawSeq);
        if (Number.isFinite(parsed)) seenSeqs.add(parsed);
      }
    }
    setLastSeq(currentLastSeq);

    const controller = new AbortController();
    let cancelled = false;
    let attempt = 0;
    let retryHintMs: number | null = null;
    let refreshedAfter401 = false;

    const run = async () => {
      while (!cancelled && !controller.signal.aborted) {
        useTaskStore.getState().setStreaming(true, null);
        let completedTerminal = false;

        try {
          const url = resolveStreamUrl(taskId, baseUrl);
          const events = streamSseEvents(url, {
            accessToken: getTokenRef.current(),
            lastEventId: currentLastSeq > 0 ? currentLastSeq : null,
            signal: controller.signal,
            fetchImpl: fetchRef.current,
          });

          for await (const frame of events) {
            if (cancelled || controller.signal.aborted) return;
            if (frame.retry !== null && frame.retry >= 0) {
              retryHintMs = frame.retry;
            }
            attempt = 0;
            setReconnectAttempt(0);

            const seq = frame.data.seq;
            if (!seenSeqs.has(seq)) {
              seenSeqs.add(seq);
              if (seq > currentLastSeq) {
                currentLastSeq = seq;
                setLastSeq(seq);
              }
              useTaskStore.getState().applyEvent(frame.data);
              onEventRef.current?.(frame.data);
            }

            if (TERMINAL_EVENT_TYPES.has(frame.data.type)) {
              completedTerminal = true;
              break;
            }
          }

          const postStatus = useTaskStore.getState().execution.status;
          if (completedTerminal || TERMINAL_TASK_STATUSES.includes(postStatus)) {
            useTaskStore.getState().setStreaming(false, null);
            return;
          }
        } catch (err) {
          if (cancelled || controller.signal.aborted) return;

          if (err instanceof SseHttpError) {
            if (err.status === 401 && !refreshedAfter401) {
              refreshedAfter401 = true;
              try {
                const tokenRes = await apiClient.refresh();
                setAccessToken(tokenRes.access_token, tokenRes.expires_in);
                continue;
              } catch {
                useTaskStore.getState().setStreaming(false, err.message);
                return;
              }
            }
            if (err.status === 401 || err.status === 403 || err.status === 404) {
              useTaskStore.getState().setStreaming(false, err.message);
              return;
            }
          }

          if (attempt >= maxRetries) {
            const msg = err instanceof Error ? err.message : "Stream connection failed";
            useTaskStore.getState().setStreaming(false, msg);
            return;
          }
        }

        if (cancelled || controller.signal.aborted) return;
        const delayMs = retryHintMs ?? computeBackoffDelay(attempt, baseDelayMs, maxDelayMs);
        retryHintMs = null;
        attempt += 1;
        setReconnectAttempt(attempt);
        await sleepWithAbort(delayMs, controller.signal);
      }
    };

    void run();

    return () => {
      cancelled = true;
      controller.abort();
      useTaskStore.getState().setStreaming(false, null);
    };
  }, [taskId, enabled, baseUrl, baseDelayMs, maxDelayMs, maxRetries, nonce]);

  return {
    isStreaming,
    reconnectAttempt,
    lastSeq,
    error: streamError,
    reconnect,
  };
}
