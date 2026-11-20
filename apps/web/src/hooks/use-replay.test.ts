/**
 * Unit tests for useReplay hook covering timeline load, seq seeking, playback speed, and jumpToLive.
 *
 * Purpose: Verify deterministic state rewind/fast-forward using store reducer and timers.
 * Constraints: No JSX (pure .ts), fake timers restored in afterEach, zero `any`.
 */

import type { AnyEvent, ReplayResponse } from "@agent/contracts";
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useReplay } from "@/hooks/use-replay";
import { apiClient } from "@/lib/api-client";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

function makeReplayEvents(): readonly AnyEvent[] {
  return [
    {
      id: "e-1",
      seq: 1,
      ts: "2026-11-14T00:00:01Z",
      task_id: "t-rep",
      type: "task_started",
      payload: { mode: "fast", prompt_preview: "Run script" },
    },
    {
      id: "e-2",
      seq: 2,
      ts: "2026-11-14T00:00:02Z",
      task_id: "t-rep",
      type: "thought",
      payload: { delta: null, full: "Step 1 done" },
    },
    {
      id: "e-3",
      seq: 3,
      ts: "2026-11-14T00:00:03Z",
      task_id: "t-rep",
      type: "terminal_output",
      payload: {
        session_id: "sess-1",
        stream: "stdout",
        chunk: "hello stdout",
      },
    },
    {
      id: "e-4",
      seq: 4,
      ts: "2026-11-14T00:00:04Z",
      task_id: "t-rep",
      type: "task_done",
      payload: { summary: "Finished", deliverables: [], assumptions: [] },
    },
  ];
}

describe("useReplay", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useTaskStore.getState().reset();
    useUiStore.setState({ locale: "en" });
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("loads replay timeline, seeks deterministically by seq, and returns to live", async () => {
    const events = makeReplayEvents();
    const replayPayload: ReplayResponse = {
      task: {
        id: "t-rep",
        title: "Replay test",
        status: "done",
        mode: "fast",
        spent_usd: "0.01",
        created_at: "2026-11-14T00:00:00Z",
        finished_at: "2026-11-14T00:00:04Z",
      },
      events: [...events],
      files: [],
    };
    const spy = vi.spyOn(apiClient, "getTaskReplay").mockResolvedValue(replayPayload);

    const { result } = renderHook(() => useReplay({ taskId: "t-rep", locale: "en" }));

    await act(async () => {
      const ok = await result.current.loadReplay();
      expect(ok).toBe(true);
    });

    expect(spy).toHaveBeenCalledWith("t-rep");
    expect(result.current.replayMode).toBe("replay");
    expect(result.current.totalEvents).toBe(4);
    expect(useTaskStore.getState().execution.status).toBe("done");

    act(() => {
      result.current.seekToSeq(2);
    });
    expect(result.current.currentSeq).toBe(2);
    expect(result.current.currentIndex).toBe(1);
    expect(useTaskStore.getState().execution.status).toBe("running");
    expect(useTaskStore.getState().execution.terminalLines).toHaveLength(0);

    act(() => {
      result.current.jumpToLive();
    });
    expect(result.current.replayMode).toBe("live");
    expect(useTaskStore.getState().replayMode).toBe("live");
  });

  it("plays forward across events at configured speed and pauses at end", () => {
    vi.useFakeTimers();
    const events = makeReplayEvents();
    useTaskStore.getState().loadReplayTimeline(events, 4);

    const { result } = renderHook(() =>
      useReplay({ taskId: "t-rep", baseIntervalMs: 800 }),
    );

    act(() => {
      result.current.setSpeed(4);
    });
    expect(result.current.speed).toBe(4);

    act(() => {
      result.current.play();
    });
    expect(result.current.currentSeq).toBe(1);
    expect(result.current.isPlaying).toBe(true);

    act(() => {
      vi.advanceTimersByTime(200);
    });
    expect(result.current.currentSeq).toBe(2);

    act(() => {
      vi.advanceTimersByTime(400);
    });
    expect(result.current.currentSeq).toBe(4);
    expect(result.current.isPlaying).toBe(false);
  });
});
