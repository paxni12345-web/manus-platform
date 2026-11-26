/**
 * Unit tests for useGuiSession verifying reconnect does not duplicate events or steps.
 */

import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useGuiSession } from "@/hooks/useGuiSession";
import { apiClient } from "@/lib/api-client";

describe("useGuiSession", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("deduplicates replayed events across reconnects", async () => {
    vi.spyOn(apiClient, "request")
      .mockResolvedValueOnce({
        id: "gui-1",
        task_id: "task-1",
        env_kind: "linux_desktop",
        state: "running",
        steps: [],
      })
      .mockResolvedValueOnce({
        session_id: "gui-1",
        token: "tok-1",
        expires_at: "2026-11-26T10:00:00Z",
        stream_url: "/gui-sessions/gui-1/stream?token=tok-1",
      })
      .mockResolvedValueOnce({
        id: "gui-1",
        task_id: "task-1",
        env_kind: "linux_desktop",
        state: "running",
        steps: [],
      })
      .mockResolvedValueOnce({
        session_id: "gui-1",
        token: "tok-2",
        expires_at: "2026-11-26T10:01:00Z",
        stream_url: "/gui-sessions/gui-1/stream?token=tok-2",
      });

    const { result } = renderHook(() => useGuiSession("gui-1"));

    await act(async () => {
      await result.current.connect();
    });
    expect(result.current.connectionStatus).toBe("connected");

    act(() => {
      result.current.ingestEvent({
        event_id: "evt-1",
        step: { id: "s0", stepIndex: 0, actionKind: "click", ok: true },
        action: { kind: "click", x: 100, y: 120 },
      });
    });
    expect(result.current.steps).toHaveLength(1);

    await act(async () => {
      await result.current.reconnect();
    });
    expect(result.current.streamUrl).toBe("/gui-sessions/gui-1/stream?token=tok-2");

    // Replaying the same event_id after reconnect must not duplicate the step
    act(() => {
      result.current.ingestEvent({
        event_id: "evt-1",
        step: { id: "s0", stepIndex: 0, actionKind: "click", ok: true },
      });
    });
    expect(result.current.steps).toHaveLength(1);
  });
});
