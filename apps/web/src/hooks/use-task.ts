/**
 * Active task query + live SSE stream subscription hook unified with task-store.
 *
 * Purpose: Fetch task details via React Query, attach SSE event streaming, and expose task actions.
 * Automatically closes SSE on unmount or terminal status and supports replay scrubbing selectors.
 */

"use client";

import type {
  CancelTaskResponse,
  OkResponse,
  PostTaskMessageRequest,
  TaskDetailResponse,
  TaskStatus,
} from "@agent/contracts";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { apiClient, type ApiClientError } from "@/lib/api-client";
import { getAccessToken } from "@/lib/auth";
import type { TaskExecutionState } from "@/lib/event-reducer";
import { streamSseEvents } from "@/lib/sse-client";
import { useTaskStore, type TaskViewMode } from "@/stores/task-store";

const TERMINAL_STATUSES = new Set<TaskStatus>(["done", "failed", "cancelled"]);

export interface UseTaskOptions {
  readonly streamEnabled?: boolean;
  readonly apiBaseUrl?: string;
}

export interface UseTaskResult {
  readonly task: TaskDetailResponse | null;
  readonly execution: TaskExecutionState;
  readonly replayMode: TaskViewMode;
  readonly isStreaming: boolean;
  readonly streamError: string | null;
  readonly isLoading: boolean;
  readonly isError: boolean;
  readonly error: ApiClientError | Error | null;
  readonly refetch: () => Promise<unknown>;
  readonly postMessage: (body: PostTaskMessageRequest) => Promise<OkResponse>;
  readonly cancelTask: () => Promise<CancelTaskResponse>;
  readonly seekReplay: (seq: number) => void;
  readonly returnToLive: () => void;
}

/** Load task metadata, hydrate Zustand store, and stream live SSE events until completion. */
export function useTask(
  taskId: string | null | undefined,
  options: UseTaskOptions = {},
): UseTaskResult {
  const streamEnabled = options.streamEnabled ?? true;
  const queryClient = useQueryClient();

  const activeTask = useTaskStore((state) => state.activeTask);
  const execution = useTaskStore((state) => state.execution);
  const replayMode = useTaskStore((state) => state.replayMode);
  const isStreaming = useTaskStore((state) => state.isStreaming);
  const streamError = useTaskStore((state) => state.streamError);
  const setActiveTask = useTaskStore((state) => state.setActiveTask);
  const applyEvent = useTaskStore((state) => state.applyEvent);
  const setStreaming = useTaskStore((state) => state.setStreaming);
  const seekReplay = useTaskStore((state) => state.seekReplay);
  const returnToLive = useTaskStore((state) => state.returnToLive);

  const query = useQuery({
    queryKey: ["task", taskId],
    queryFn: () => apiClient.getTask(taskId as string),
    enabled: Boolean(taskId),
  });

  useEffect(() => {
    if (query.data && useTaskStore.getState().activeTask?.id !== query.data.id) {
      setActiveTask(query.data);
    }
  }, [query.data, setActiveTask]);

  const currentStatus =
    execution.taskId === taskId ? execution.status : (query.data?.status ?? null);
  const isTerminal = currentStatus !== null && TERMINAL_STATUSES.has(currentStatus);

  useEffect(() => {
    if (!taskId || !streamEnabled || isTerminal) {
      setStreaming(false, null);
      return;
    }

    const baseUrl = (
      options.apiBaseUrl ??
      process.env.NEXT_PUBLIC_API_BASE_URL ??
      "http://localhost:8000"
    ).replace(/\/+$/, "");
    const streamUrl = `${baseUrl}/v1/tasks/${encodeURIComponent(taskId)}/events`;
    const controller = new AbortController();
    let active = true;

    const connect = async (): Promise<void> => {
      setStreaming(true, null);
      try {
        const lastSeq = useTaskStore.getState().execution.lastSeq;
        for await (const frame of streamSseEvents(streamUrl, {
          accessToken: getAccessToken(),
          lastEventId: lastSeq > 0 ? lastSeq : null,
          signal: controller.signal,
        })) {
          if (!active) break;
          applyEvent(frame.data);
        }
        if (active) setStreaming(false, null);
      } catch (err) {
        if (!active || controller.signal.aborted) return;
        const msg = err instanceof Error ? err.message : "SSE stream disconnected";
        setStreaming(false, msg);
      }
    };

    void connect();
    return () => {
      active = false;
      controller.abort();
      setStreaming(false, null);
    };
  }, [applyEvent, isTerminal, options.apiBaseUrl, setStreaming, streamEnabled, taskId]);

  const messageMutation = useMutation({
    mutationFn: (body: PostTaskMessageRequest) => apiClient.postTaskMessage(taskId as string, body),
  });

  const cancelMutation = useMutation({
    mutationFn: () => apiClient.cancelTask(taskId as string),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["task", taskId] });
      void queryClient.invalidateQueries({ queryKey: ["tasks"] });
    },
  });

  return {
    task: activeTask?.id === taskId ? activeTask : (query.data ?? null),
    execution,
    replayMode,
    isStreaming,
    streamError,
    isLoading: query.isLoading,
    isError: query.isError,
    error: (query.error as ApiClientError | Error | null) ?? null,
    refetch: () => query.refetch(),
    postMessage: (body) => messageMutation.mutateAsync(body),
    cancelTask: () => cancelMutation.mutateAsync(),
    seekReplay,
    returnToLive,
  };
}
