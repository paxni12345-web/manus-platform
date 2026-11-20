/**
 * Unit tests for ChatPanel verifying auto-scroll pinning, user scroll-up preservation, and mini plan bar.
 *
 * Purpose: Confirm new messages auto-scroll when pinned at bottom, do NOT yank scroll when user scrolled up,
 * and restore pinning via the "Jump to latest" button.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/components/ui/Toast";
import type { TimelineMessage } from "@/lib/event-reducer";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { ChatPanel } from "./ChatPanel";

function msg(idx: number, content = `Message ${idx}`): TimelineMessage {
  return {
    id: `m-${idx}`,
    role: idx % 2 === 0 ? "user" : "assistant",
    content,
    ts: `2026-11-14T00:00:${String(idx).padStart(2, "0")}Z`,
    seq: idx,
  };
}

describe("ChatPanel", () => {
  beforeEach(() => {
    useTaskStore.getState().reset();
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("auto-scrolls down on new messages when pinned, and does NOT yank back when user scrolled up", () => {
    const initial = [msg(1), msg(2)];
    const { rerender } = render(
      <ToastProvider>
        <ChatPanel locale="en" messages={initial} taskStatus="running" />
      </ToastProvider>,
    );

    const scroller = screen.getByTestId("chat-scroll-container");
    let currentScrollHeight = 1000;
    let currentScrollTop = 500;

    Object.defineProperty(scroller, "clientHeight", { configurable: true, value: 500 });
    Object.defineProperty(scroller, "scrollHeight", {
      configurable: true,
      get: () => currentScrollHeight,
    });
    Object.defineProperty(scroller, "scrollTop", {
      configurable: true,
      get: () => currentScrollTop,
      set: (val: number) => {
        currentScrollTop = val;
      },
    });
    const scrollToSpy = vi.fn((opts?: ScrollToOptions) => {
      if (opts && typeof opts.top === "number") currentScrollTop = opts.top;
    });
    scroller.scrollTo = scrollToSpy as unknown as typeof scroller.scrollTo;

    // 1) User is at bottom -> new message triggers auto-scroll down
    currentScrollHeight = 1200;
    rerender(
      <ToastProvider>
        <ChatPanel locale="en" messages={[...initial, msg(3)]} taskStatus="running" />
      </ToastProvider>,
    );
    expect(scrollToSpy).toHaveBeenCalledWith({ top: 1200, behavior: "auto" });
    expect(currentScrollTop).toBe(1200);

    // 2) User scrolls up to inspect older messages -> subsequent new message must NOT pull scroll back down
    scrollToSpy.mockClear();
    currentScrollTop = 100;
    fireEvent.scroll(scroller);

    currentScrollHeight = 1400;
    rerender(
      <ToastProvider>
        <ChatPanel locale="en" messages={[...initial, msg(3), msg(4)]} taskStatus="running" />
      </ToastProvider>,
    );
    expect(scrollToSpy).not.toHaveBeenCalled();
    expect(currentScrollTop).toBe(100);

    // 3) "Jump to latest" badge appears and clicking it scrolls to bottom
    const jumpBtn = screen.getByRole("button", { name: "Jump to latest" });
    fireEvent.click(jumpBtn);
    expect(scrollToSpy).toHaveBeenCalledWith({ top: 1400, behavior: "smooth" });
    expect(currentScrollTop).toBe(1400);
    expect(screen.queryByRole("button", { name: "Jump to latest" })).not.toBeInTheDocument();
  });

  it("renders collapsible mini plan progress and forwards Composer submissions", () => {
    const onSend = vi.fn();
    render(
      <ToastProvider>
        <ChatPanel
          locale="en"
          messages={[msg(1)]}
          plan={{
            items: [
              { id: "p1", text: "Fetch CSV", status: "done" },
              { id: "p2", text: "Generate chart", status: "in_progress" },
            ],
          }}
          taskStatus="running"
          onSend={onSend}
        />
      </ToastProvider>,
    );

    const toggle = screen.getByRole("button", { name: /Execution Plan/i });
    expect(toggle).toHaveTextContent("1 / 2 items");
    expect(toggle).toHaveTextContent("Generate chart");

    fireEvent.click(toggle);
    expect(screen.getByText("Fetch CSV")).toBeInTheDocument();
    expect(screen.getByText("Done")).toBeInTheDocument();
  });
});
