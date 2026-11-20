/**
 * Unit tests for useTaskStream verifying Last-Event-ID reconnect, seq dedupe, and terminal stop.
 *
 * Purpose: Confirm mid-stream disconnection reconnects via backoff without dropping or duplicating events.
 * Constraints: Zero `any`, deterministic fetch mocks, < 180 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { act, cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useTaskStore } from "@/stores/task-store";

import { useTaskStream } from "./use-task-stream";

function encodeSseFrame(seq: number, type: string, payload: Record<string, unknown>, taskId = "t_1"): Uint8Array {
  const envelope = {
    id: `ev_${seq}`,
    task_id: taskId,
    seq,
    type,
    ts: `2026-11-14T00:00:0${seq}Z`,
    payload,
  };
  return new TextEncoder().encode(`id: ${seq}\nevent: ${type}\ndata: ${JSON.stringify(envelope)}\n\n`);
}

function makeBrokenStream(chunks: Uint8Array[], failAfter: boolean): ReadableStream<Uint8Array> {
  let index = 0;
  return new ReadableStream<Uint8Array>({
    pull(controller) {
      const next = chunks[index];
      index += 1;
      if (next) {
        controller.enqueue(next);
        return;
      }
      if (failAfter) {
        controller.error(new Error("socket dropped mid-task"));
      } else {
        controller.close();
      }
    },
  });
}

describe("useTaskStream", () => {
  beforeEach(() => {
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("reconnects with Last-Event-ID after mid-stream drop without dropping or duplicating events", async () => {
    const receivedHeaders: Array<string | null> = [];
    let attempt = 0;

    const mockFetch = vi.fn<typeof fetch>(async (_input, init) => {
      attempt += 1;
      const hdrs = new Headers(init?.headers);
      receivedHeaders.push(hdrs.get("Last-Event-ID"));

      if (attempt === 1) {
        return new Response(
          makeBrokenStream(
            [
              encodeSseFrame(1, "task_started", { mode: "fast" }),
              encodeSseFrame(2, "thought", { delta: "step 1", full: null }),
            ],
            true,
          ),
          { status: 200, headers: { "Content-Type": "text/event-stream" } },
        );
      }

      // Server replays seq 2 overlap plus seq 3 & terminal seq 4.
      return new Response(
        makeBrokenStream(
          [
            encodeSseFrame(2, "thought", { delta: "step 1", full: null }),
            encodeSseFrame(3, "thought", { delta: null, full: "step 1 done" }),
            encodeSseFrame(4, "task_done", { summary: "Finished", deliverables: [], assumptions: [] }),
          ],
          false,
        ),
        { status: 200, headers: { "Content-Type": "text/event-stream" } },
      );
    });

    const { result } = renderHook(() =>
      useTaskStream("t_1", {
        baseUrl: "http://api.test",
        baseDelayMs: 5,
        maxDelayMs: 10,
        fetchImpl: mockFetch,
        getToken: () => "tok_secret",
      }),
    );

    await waitFor(() => {
      expect(useTaskStore.getState().execution.status).toBe("done");
    });

    expect(mockFetch).toHaveBeenCalledTimes(2);
    expect(receivedHeaders).toEqual([null, "2"]);
    expect(result.current.lastSeq).toBe(4);
    expect(result.current.isStreaming).toBe(false);

    const events = useTaskStore.getState().execution.events;
    expect(events.map((e) => e.seq)).toEqual([1, 2, 3, 4]);
    expect(useTaskStore.getState().execution.messages).toHaveLength(2);
  });

  it("stops cleanly on fatal HTTP 403 and exposes error without retrying", async () => {
    const mockFetch = vi.fn<typeof fetch>(async () =>
      new Response("forbidden", { status: 403 }),
    );

    const { result, unmount } = renderHook(() =>
      useTaskStream("t_forbidden", {
        baseUrl: "http://api.test",
        baseDelayMs: 5,
        fetchImpl: mockFetch,
      }),
    );

    await waitFor(() => {
      expect(result.current.error).toContain("403");
    });

    expect(mockFetch).toHaveBeenCalledTimes(1);
    expect(result.current.isStreaming).toBe(false);
    act(() => unmount());
  });
});
