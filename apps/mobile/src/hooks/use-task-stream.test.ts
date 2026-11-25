import type { AnyEvent } from "@agent/contracts";
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("react-native-sse", () => ({
  default: vi.fn(),
}));

vi.mock("expo-secure-store", () => ({
  WHEN_UNLOCKED_THIS_DEVICE_ONLY: 6,
  getItemAsync: vi.fn(),
  setItemAsync: vi.fn(),
  deleteItemAsync: vi.fn(),
}));

import { useTaskStream, type EventSourceFactory, type SseSourceLike } from "./use-task-stream";

type Listener = (event: { data?: string | null; lastEventId?: string | null }) => void;

class MockSseSource implements SseSourceLike {
  listeners = new Map<string, Listener[]>();
  closed = false;

  addEventListener(type: string, listener: Listener): void {
    const existing = this.listeners.get(type) ?? [];
    existing.push(listener);
    this.listeners.set(type, existing);
  }

  emit(type: string, data?: unknown): void {
    const payload = data === undefined ? {} : { data: JSON.stringify(data) };
    for (const fn of this.listeners.get(type) ?? []) {
      fn(payload);
    }
  }

  close(): void {
    this.closed = true;
  }
}

describe("use-task-stream", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("reconnects with Last-Event-ID on drop and deduplicates replayed events", () => {
    const sources: Array<{ headers: Record<string, string>; instance: MockSseSource }> = [];
    const factory: EventSourceFactory = (_url, options) => {
      const instance = new MockSseSource();
      sources.push({ headers: options.headers, instance });
      return instance;
    };

    const ev1: AnyEvent = {
      id: "e1",
      task_id: "t1",
      seq: 1,
      type: "task_started",
      ts: "2026-11-25T10:00:00Z",
      payload: { mode: "fast" },
    };
    const ev2: AnyEvent = {
      id: "e2",
      task_id: "t1",
      seq: 2,
      type: "thought",
      ts: "2026-11-25T10:00:01Z",
      payload: { delta: null, full: "Step 1 done" },
    };
    const ev3: AnyEvent = {
      id: "e3",
      task_id: "t1",
      seq: 3,
      type: "task_done",
      ts: "2026-11-25T10:00:02Z",
      payload: { summary: "Finished", deliverables: [], assumptions: [] },
    };

    const { result } = renderHook(() =>
      useTaskStream({
        taskId: "t1",
        baseUrl: "https://api.example.com",
        getToken: () => "tok_1",
        reconnectBaseMs: 500,
        createEventSource: factory,
      }),
    );

    expect(sources).toHaveLength(1);
    act(() => {
      sources[0]!.instance.emit("open");
      sources[0]!.instance.emit("task_started", ev1);
      sources[0]!.instance.emit("error");
    });

    expect(result.current.state.lastSeq).toBe(1);
    expect(result.current.connectionStatus).toBe("error");

    act(() => {
      vi.advanceTimersByTime(500);
    });

    expect(sources).toHaveLength(2);
    expect(sources[1]!.headers["Last-Event-ID"]).toBe("1");

    act(() => {
      sources[1]!.instance.emit("open");
      // Server replays seq 1, then sends seq 2 and 3
      sources[1]!.instance.emit("task_started", ev1);
      sources[1]!.instance.emit("thought", ev2);
      sources[1]!.instance.emit("task_done", ev3);
    });

    expect(result.current.state.events).toHaveLength(3);
    expect(result.current.state.status).toBe("done");
    expect(result.current.connectionStatus).toBe("closed");
  });
});
