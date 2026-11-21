/**
 * Unit tests for useTakeover hook.
 *
 * Purpose: Verify start/release API calls, TakeoverSocketClient connection, frame updates, and input sending.
 */

import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/lib/api-client";

import { useTakeover } from "./use-takeover";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  readyState = 1;
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: ((err: Event) => void) | null = null;
  onmessage: ((evt: { data: string }) => void) | null = null;
  sent: string[] = [];
  closed = false;

  constructor(public readonly url: string) {
    FakeWebSocket.instances.push(this);
  }

  send(data: string): void {
    this.sent.push(data);
  }

  close(): void {
    this.closed = true;
    this.readyState = 3;
    this.onclose?.();
  }
}

describe("useTakeover", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    FakeWebSocket.instances = [];
  });

  it("starts takeover, connects WebSocket, receives frames, sends input, and releases", async () => {
    const reqSpy = vi
      .spyOn(apiClient, "request")
      .mockResolvedValueOnce({
        session_id: "sess-1",
        ws_url: "wss://localhost/takeover/sess-1",
      })
      .mockResolvedValueOnce({ ok: true });

    const { result } = renderHook(() =>
      useTakeover("task-1", {
        WebSocketImpl: FakeWebSocket as unknown as typeof WebSocket,
      }),
    );

    await act(async () => {
      await result.current.startTakeover();
    });

    expect(reqSpy).toHaveBeenCalledWith("/v1/tasks/task-1/takeover/start", {
      method: "POST",
    });
    expect(result.current.active).toBe(true);
    expect(result.current.sessionId).toBe("sess-1");

    const ws = FakeWebSocket.instances[0];
    expect(ws).toBeDefined();

    act(() => {
      ws?.onopen?.();
      ws?.onmessage?.({
        data: JSON.stringify({ type: "frame", data: "base64img", width: 1280, height: 720 }),
      });
    });

    expect(result.current.connected).toBe(true);
    expect(result.current.frame?.data).toBe("base64img");

    const sentOk = result.current.sendInput({ type: "click", x: 100, y: 200 }, 1000);
    expect(sentOk).toBe(true);
    expect(ws?.sent).toHaveLength(1);

    await act(async () => {
      await result.current.releaseTakeover();
    });

    expect(reqSpy).toHaveBeenLastCalledWith("/v1/tasks/task-1/takeover/release", {
      method: "POST",
    });
    expect(result.current.active).toBe(false);
    expect(result.current.connected).toBe(false);
    expect(ws?.closed).toBe(true);
  });
});
