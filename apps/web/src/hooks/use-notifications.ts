/**
 * Notification feed hook with live SSE updates into useNotificationStore and preferences management.
 *
 * Purpose: Load notifications, stream new notifications via SSE, mark read/all-read, and update preferences.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { apiClient, type ApiClientError } from "@/lib/api-client";
import { getAccessToken } from "@/lib/auth";
import {
  useNotificationStore,
  type NotificationItem,
} from "@/stores/notification-store";

export interface NotificationPreferences {
  readonly in_app: boolean;
  readonly email_digest: boolean;
  readonly task_completed: boolean;
  readonly task_failed: boolean;
}

export type UpdateNotificationPreferencesInput = Partial<NotificationPreferences>;

export interface UseNotificationsOptions {
  readonly enabled?: boolean;
  readonly enableStream?: boolean;
  readonly baseUrl?: string;
  readonly fetchImpl?: typeof fetch;
}

export interface UseNotificationsResult {
  readonly items: readonly NotificationItem[];
  readonly unreadCount: number;
  readonly preferences: NotificationPreferences | null;
  readonly isLoading: boolean;
  readonly error: ApiClientError | Error | null;
  readonly markRead: (id: string) => Promise<void>;
  readonly markAllRead: () => Promise<void>;
  readonly updatePreferences: (
    input: UpdateNotificationPreferencesInput,
  ) => Promise<NotificationPreferences>;
  readonly refetch: () => Promise<unknown>;
}

const enc = encodeURIComponent;

function parseSseDataLines(chunk: string, onItem: (item: NotificationItem) => void): void {
  for (const line of chunk.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed.startsWith("data:")) continue;
    const raw = trimmed.slice(5).trim();
    if (!raw || raw === "[DONE]") continue;
    try {
      const parsed = JSON.parse(raw) as Partial<NotificationItem>;
      if (typeof parsed.id === "string" && typeof parsed.title === "string") {
        onItem(parsed as NotificationItem);
      }
    } catch {
      // Ignore malformed SSE payload frames.
    }
  }
}

/** Subscribe to notification list, live SSE updates, read mutations, and preferences. */
export function useNotifications(
  options: UseNotificationsOptions = {},
): UseNotificationsResult {
  const { enabled = true, enableStream = true, baseUrl, fetchImpl } = options;
  const queryClient = useQueryClient();

  const items = useNotificationStore((s) => s.items);
  const unreadCount = useNotificationStore((s) => s.unreadCount);
  const setItems = useNotificationStore((s) => s.setItems);
  const addItem = useNotificationStore((s) => s.addItem);
  const markReadInStore = useNotificationStore((s) => s.markRead);
  const markAllReadInStore = useNotificationStore((s) => s.markAllRead);

  const listQuery = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiClient.request<NotificationItem[]>("/v1/notifications"),
    enabled,
  });

  useEffect(() => {
    if (listQuery.data) {
      const incomingIds = new Set(listQuery.data.map((item) => item.id));
      const existingExtras = useNotificationStore
        .getState()
        .items.filter((item) => !incomingIds.has(item.id));
      setItems([...existingExtras, ...listQuery.data]);
    }
  }, [listQuery.data, setItems]);

  const prefsQuery = useQuery({
    queryKey: ["notifications", "preferences"],
    queryFn: () =>
      apiClient.request<NotificationPreferences>("/v1/notifications/preferences"),
    enabled,
  });

  useEffect(() => {
    if (!enabled || !enableStream) return undefined;
    const controller = new AbortController();
    const resolvedBase = (
      baseUrl ??
      process.env.NEXT_PUBLIC_API_BASE_URL ??
      "http://localhost:8000"
    ).replace(/\/+$/, "");
    const doFetch = fetchImpl ?? ((input, init) => fetch(input, init));

    void (async () => {
      try {
        const headers: Record<string, string> = { Accept: "text/event-stream" };
        const token = getAccessToken();
        if (token) headers.Authorization = `Bearer ${token}`;

        const res = await doFetch(`${resolvedBase}/v1/notifications/stream`, {
          headers,
          credentials: "include",
          signal: controller.signal,
        });
        if (!res.ok || !res.body) return;

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (!controller.signal.aborted) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const parts = buffer.split("\n\n");
          buffer = parts.pop() ?? "";
          for (const part of parts) {
            parseSseDataLines(part, addItem);
          }
        }
      } catch {
        // Ignore abort/network errors on teardown.
      }
    })();

    return () => {
      controller.abort();
    };
  }, [addItem, baseUrl, enableStream, enabled, fetchImpl]);

  const markReadMutation = useMutation({
    mutationFn: (id: string) =>
      apiClient.request<void>(`/v1/notifications/${enc(id)}/read`, { method: "POST" }),
    onMutate: (id) => {
      markReadInStore(id);
    },
  });

  const markAllMutation = useMutation({
    mutationFn: () =>
      apiClient.request<void>("/v1/notifications/read-all", { method: "POST" }),
    onMutate: () => {
      markAllReadInStore();
    },
  });

  const prefsMutation = useMutation({
    mutationFn: (input: UpdateNotificationPreferencesInput) =>
      apiClient.request<NotificationPreferences>("/v1/notifications/preferences", {
        method: "PATCH",
        body: input,
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["notifications", "preferences"], updated);
    },
  });

  return {
    items,
    unreadCount,
    preferences: prefsQuery.data ?? null,
    isLoading: listQuery.isLoading || prefsQuery.isLoading,
    error:
      ((listQuery.error ?? prefsQuery.error) as ApiClientError | Error | null) ?? null,
    markRead: (id) => markReadMutation.mutateAsync(id),
    markAllRead: () => markAllMutation.mutateAsync(),
    updatePreferences: (input) => prefsMutation.mutateAsync(input),
    refetch: () => listQuery.refetch(),
  };
}
