/**
 * Unit tests for useNotifications hook.
 *
 * Purpose: Verify notification list loading, live SSE updates into useNotificationStore,
 * markRead, markAllRead, and preferences updates.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/lib/api-client";
import { useNotificationStore } from "@/stores/notification-store";

import { useNotifications } from "./use-notifications";

function createWrapper(): React.FC<{ readonly children: React.ReactNode }> {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return ({ children }) =>
    React.createElement(QueryClientProvider, { client }, children);
}

function makeSseStreamResponse(events: readonly string[]): Response {
  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of events) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
  return new Response(stream, {
    status: 200,
    headers: { "Content-Type": "text/event-stream" },
  });
}

describe("useNotifications", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useNotificationStore.getState().reset();
  });

  it("loads notifications, ingests live SSE events, and marks read/all-read", async () => {
    const reqSpy = vi.spyOn(apiClient, "request").mockImplementation(async (path) => {
      if (path === "/v1/notifications") {
        return [
          {
            id: "n-1",
            type: "task_done",
            title: "Task 1 finished",
            body: "Done",
            read: false,
            created_at: "2026-11-20T00:00:00Z",
          },
        ];
      }
      if (path === "/v1/notifications/preferences") {
        return {
          in_app: true,
          email_digest: false,
          task_completed: true,
          task_failed: true,
        };
      }
      return undefined;
    });

    const ssePayload = `data: ${JSON.stringify({
      id: "n-2",
      type: "task_failed",
      title: "Task 2 failed",
      body: "Error",
      read: false,
      created_at: "2026-11-20T00:01:00Z",
    })}\n\n`;
    const fetchImpl = vi.fn().mockResolvedValue(makeSseStreamResponse([ssePayload]));

    const { result } = renderHook(
      () => useNotifications({ fetchImpl }),
      { wrapper: createWrapper() },
    );

    await waitFor(() => expect(result.current.unreadCount).toBe(2));
    expect(result.current.items.map((i) => i.id)).toEqual(["n-2", "n-1"]);

    await act(async () => {
      await result.current.markRead("n-2");
    });
    expect(result.current.unreadCount).toBe(1);
    expect(reqSpy).toHaveBeenCalledWith("/v1/notifications/n-2/read", { method: "POST" });

    await act(async () => {
      await result.current.markAllRead();
    });
    expect(result.current.unreadCount).toBe(0);
    expect(reqSpy).toHaveBeenCalledWith("/v1/notifications/read-all", { method: "POST" });
  });

  it("updates notification preferences", async () => {
    vi.spyOn(apiClient, "request").mockImplementation(async (path, opts) => {
      if (path === "/v1/notifications") return [];
      if (path === "/v1/notifications/preferences" && !opts?.method) {
        return { in_app: true, email_digest: false, task_completed: true, task_failed: true };
      }
      if (path === "/v1/notifications/preferences" && opts?.method === "PATCH") {
        return { in_app: true, email_digest: true, task_completed: true, task_failed: true };
      }
      return undefined;
    });

    const { result } = renderHook(
      () => useNotifications({ enableStream: false }),
      { wrapper: createWrapper() },
    );

    await waitFor(() => expect(result.current.preferences?.in_app).toBe(true));

    await act(async () => {
      await result.current.updatePreferences({ email_digest: true });
    });

    await waitFor(() =>
      expect(result.current.preferences?.email_digest).toBe(true),
    );
  });
});
