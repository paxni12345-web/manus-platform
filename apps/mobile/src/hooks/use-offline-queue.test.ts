import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("expo-secure-store", () => ({
  WHEN_UNLOCKED_THIS_DEVICE_ONLY: 6,
  getItemAsync: vi.fn(),
  setItemAsync: vi.fn(),
  deleteItemAsync: vi.fn(),
}));

import { useOfflineQueue } from "./use-offline-queue";

describe("use-offline-queue", () => {
  it("queues messages while offline and flushes FIFO once without duplicates when back online", async () => {
    const delivered: string[] = [];
    const sendMessage = vi.fn(async (_taskId: string, body: { content?: string | null }) => {
      await new Promise((r) => setTimeout(r, 5));
      delivered.push(body.content ?? "");
      return { ok: true };
    });

    const { result, rerender } = renderHook(
      ({ isOnline }: { isOnline: boolean }) => useOfflineQueue({ isOnline, sendMessage }),
      { initialProps: { isOnline: false } },
    );

    await act(async () => {
      const r1 = await result.current.enqueueOrSend({ taskId: "t1", content: "First" });
      const r2 = await result.current.enqueueOrSend({ taskId: "t1", content: "Second" });
      expect(r1).toEqual({ delivered: false, queued: true });
      expect(r2).toEqual({ delivered: false, queued: true });
    });

    expect(result.current.pending).toHaveLength(2);
    expect(sendMessage).not.toHaveBeenCalled();

    rerender({ isOnline: true });

    await act(async () => {
      // Trigger concurrent flush calls; single-flight guard must prevent duplicates.
      await Promise.all([result.current.flush(), result.current.flush()]);
    });

    expect(result.current.pending).toHaveLength(0);
    expect(delivered).toEqual(["First", "Second"]);
    expect(sendMessage).toHaveBeenCalledTimes(2);
  });

  it("retains failed items in queue for retry without losing them", async () => {
    let shouldFail = true;
    const sendMessage = vi.fn(async () => {
      if (shouldFail) throw new Error("Network down");
      return { ok: true };
    });

    const { result } = renderHook(() => useOfflineQueue({ isOnline: true, sendMessage }));

    await act(async () => {
      const res = await result.current.enqueueOrSend({ taskId: "t1", content: "Retry me" });
      expect(res).toEqual({ delivered: false, queued: true });
    });

    expect(result.current.pending).toHaveLength(1);

    shouldFail = false;
    await act(async () => {
      const sent = await result.current.flush();
      expect(sent).toBe(1);
    });

    expect(result.current.pending).toHaveLength(0);
  });
});
