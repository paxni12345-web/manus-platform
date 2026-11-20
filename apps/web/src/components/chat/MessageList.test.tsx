/**
 * Unit tests for MessageList verifying @tanstack/react-virtual virtualization across 1,000+ messages.
 *
 * Purpose: Confirm only a bounded virtual window is mounted in the DOM and scrolling shifts the rendered slice.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { TimelineMessage, ToolCallEntry } from "@/lib/event-reducer";

import { MessageList } from "./MessageList";

function makeMessages(count: number): TimelineMessage[] {
  return Array.from({ length: count }, (_, idx) => ({
    id: `msg-${idx}`,
    role: idx % 2 === 0 ? "user" : "assistant",
    content: `Message #${idx}`,
    ts: `2026-11-14T00:00:${String(idx % 60).padStart(2, "0")}Z`,
    seq: idx + 1,
  }));
}

describe("MessageList", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders empty state when there are no messages", () => {
    render(<MessageList messages={[]} locale="en" />);
    expect(screen.getByText("No messages in this task yet")).toBeInTheDocument();
  });

  it("virtualizes 1,000+ messages so only a small window is mounted in DOM", () => {
    const messages = makeMessages(1050);
    render(<MessageList messages={messages} locale="en" />);

    const renderedItems = screen.getAllByRole("article");
    expect(renderedItems.length).toBeGreaterThan(0);
    expect(renderedItems.length).toBeLessThan(35);

    expect(screen.getByText("Message #0")).toBeInTheDocument();
    expect(screen.queryByText("Message #999")).not.toBeInTheDocument();

    const inner = screen.getByTestId("virtual-list-inner");
    expect(Number.parseInt(inner.style.height, 10)).toBeGreaterThanOrEqual(1050 * 96);

    const scroller = screen.getByTestId("chat-scroll-container");
    Object.defineProperty(scroller, "clientHeight", { configurable: true, value: 600 });
    Object.defineProperty(scroller, "scrollHeight", { configurable: true, value: 100800 });
    Object.defineProperty(scroller, "scrollTop", { configurable: true, writable: true, value: 50000 });
    fireEvent.scroll(scroller);

    expect(screen.queryByText("Message #0")).not.toBeInTheDocument();
    const afterScrollArticles = screen.getAllByRole("article");
    expect(afterScrollArticles.length).toBeLessThan(35);
    expect(afterScrollArticles.some((el) => /Message #5\d\d/.test(el.textContent ?? ""))).toBe(true);
  });

  it("renders chronological tool call summaries alongside messages", () => {
    const messages: TimelineMessage[] = [
      { id: "m1", role: "user", content: "Run check", ts: "2026-11-14T00:00:01Z", seq: 1 },
    ];
    const toolCalls: ToolCallEntry[] = [
      {
        stepId: "s1",
        tool: "shell_exec",
        argsPreview: { cmd: "pytest" },
        status: "ok",
        outputPreview: "42 passed",
        artifacts: [],
        error: null,
        startedAt: "2026-11-14T00:00:02Z",
        finishedAt: "2026-11-14T00:00:03Z",
      },
    ];
    const onSelectToolCall = vi.fn();

    render(
      <MessageList
        messages={messages}
        toolCalls={toolCalls}
        onSelectToolCall={onSelectToolCall}
        locale="en"
      />,
    );

    const toolBtn = screen.getByRole("button", { name: /shell_exec/i });
    expect(toolBtn).toHaveTextContent("42 passed");
    fireEvent.click(toolBtn);
    expect(onSelectToolCall).toHaveBeenCalledWith(toolCalls[0]);
  });
});
