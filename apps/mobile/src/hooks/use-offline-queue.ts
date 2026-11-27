/**
 * Offline message queue hook: buffers messages while offline and flushes FIFO on reconnect without duplicates.
 */

import type { PostTaskMessageRequest } from "@agent/contracts";
import { useCallback, useEffect, useRef, useState } from "react";

import { apiClient } from "@/lib/api-client";

export interface QueuedMessage {
  readonly clientMessageId: string;
  readonly taskId: string;
  readonly content: string;
  readonly attachments?: readonly string[];
  readonly enqueuedAt: number;
}

export interface UseOfflineQueueOptions {
  readonly isOnline: boolean;
  readonly sendMessage?: (taskId: string, body: PostTaskMessageRequest) => Promise<unknown>;
}

export interface UseOfflineQueueResult {
  readonly pending: readonly QueuedMessage[];
  readonly flushing: boolean;
  readonly enqueueOrSend: (params: {
    taskId: string;
    content: string;
    attachments?: string[];
  }) => Promise<{ delivered: boolean; queued: boolean }>;
  readonly flush: () => Promise<number>;
}

export function useOfflineQueue({
  isOnline,
  sendMessage = (taskId, body) => apiClient.postTaskMessage(taskId, body),
}: UseOfflineQueueOptions): UseOfflineQueueResult {
  const [pending, setPending] = useState<QueuedMessage[]>([]);
  const [flushing, setFlushing] = useState(false);
  const queueRef = useRef<QueuedMessage[]>([]);
  const flushPromiseRef = useRef<Promise<number> | null>(null);
  const sentIdsRef = useRef<Set<string>>(new Set());
  const seqRef = useRef(0);

  const enqueue = useCallback((item: Omit<QueuedMessage, "clientMessageId" | "enqueuedAt">) => {
    seqRef.current += 1;
    const entry: QueuedMessage = {
      ...item,
      clientMessageId: `msg_${Date.now()}_${seqRef.current}`,
      enqueuedAt: Date.now(),
    };
    queueRef.current = [...queueRef.current, entry];
    setPending(queueRef.current);
    return entry;
  }, []);

  const flush = useCallback(async (): Promise<number> => {
    if (flushPromiseRef.current) return flushPromiseRef.current;
    if (!isOnline || queueRef.current.length === 0) return 0;
    const run = (async () => {
      flushPromiseRef.current = null; // overwritten synchronously below before await
      setFlushing(true);
      let sentCount = 0;

      try {
        while (queueRef.current.length > 0) {
          const next = queueRef.current[0]!;
          if (sentIdsRef.current.has(next.clientMessageId)) {
            queueRef.current = queueRef.current.slice(1);
            setPending(queueRef.current);
            continue;
          }
          try {
            await sendMessage(next.taskId, {
              content: next.content,
              attachments: next.attachments ? [...next.attachments] : undefined,
            });
            sentIdsRef.current.add(next.clientMessageId);
            queueRef.current = queueRef.current.slice(1);
            setPending(queueRef.current);
            sentCount += 1;
          } catch {
            // Stop flushing on transient error; keep remaining items in FIFO order.
            break;
          }
        }
        return sentCount;
      } finally {
        flushPromiseRef.current = null;
        setFlushing(false);
      }
    })();
    flushPromiseRef.current = run;
    return run;
  }, [isOnline, sendMessage]);

  useEffect(() => {
    if (isOnline && queueRef.current.length > 0) {
      void flush();
    }
  }, [isOnline, flush]);

  const enqueueOrSend = useCallback(
    async (params: { taskId: string; content: string; attachments?: string[] }) => {
      if (!isOnline) {
        enqueue(params);
        return { delivered: false, queued: true };
      }
      try {
        await sendMessage(params.taskId, {
          content: params.content,
          attachments: params.attachments,
        });
        return { delivered: true, queued: false };
      } catch {
        enqueue(params);
        return { delivered: false, queued: true };
      }
    },
    [isOnline, sendMessage, enqueue],
  );

  return { pending, flushing, enqueueOrSend, flush };
}
