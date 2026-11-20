/**
 * Unit tests for TerminalView verifying seq ordering, ANSI rendering, XSS safety, copy, and clear.
 *
 * Purpose: Confirm terminal_output chunks concatenate in ascending seq and render ANSI colors safely.
 * Constraints: Zero `any`, explicit cleanup, < 130 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { TerminalLine } from "@/lib/event-reducer";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { TerminalView } from "./TerminalView";

const CHUNKS: readonly TerminalLine[] = [
  {
    sessionId: "pty_1",
    stream: "stdout",
    chunk: "\u001b[1;31mFAIL\u001b[0m <script>xss()</script>\n",
    seq: 3,
    ts: "2026-11-14T00:00:03Z",
  },
  {
    sessionId: "pty_1",
    stream: "stdout",
    chunk: "boot\n",
    seq: 1,
    ts: "2026-11-14T00:00:01Z",
  },
  {
    sessionId: "pty_1",
    stream: "stdout",
    chunk: "\u001b[32mPASS\u001b[0m ok\n",
    seq: 2,
    ts: "2026-11-14T00:00:02Z",
  },
];

describe("TerminalView", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders empty state when no terminal lines exist", () => {
    render(<TerminalView locale="th" lines={[]} />);
    expect(screen.getByText("ยังไม่มีผลลัพธ์จากเทอร์มินัล")).toBeInTheDocument();
  });

  it("concatenates chunks in ascending seq order and renders ANSI colors without raw HTML", () => {
    const { container } = render(<TerminalView locale="en" lines={CHUNKS} commandTitle="pytest -q" />);

    expect(screen.getByText("pytest -q")).toBeInTheDocument();
    const pre = container.querySelector("pre");
    expect(pre).not.toBeNull();
    expect(pre?.textContent).toBe("boot\nPASS ok\nFAIL <script>xss()</script>\n");
    expect(container.querySelector("script")).toBeNull();

    const passSpan = screen.getByText("PASS");
    expect(passSpan).toHaveClass("text-emerald-500");
    const failSpan = screen.getByText("FAIL");
    expect(failSpan).toHaveClass("text-red-500", "font-bold");
  });

  it("copies ANSI-stripped text to clipboard and clears view up to latest seq", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      writable: true,
      configurable: true,
      value: { writeText },
    });

    const { rerender } = render(<TerminalView locale="en" lines={CHUNKS} />);
    fireEvent.click(screen.getByRole("button", { name: "Copy output" }));
    expect(writeText).toHaveBeenCalledWith("boot\nPASS ok\nFAIL <script>xss()</script>\n");

    fireEvent.click(screen.getByRole("button", { name: "Clear view" }));
    expect(screen.getByText("No terminal output yet")).toBeInTheDocument();

    rerender(
      <TerminalView
        locale="en"
        lines={[
          ...CHUNKS,
          { sessionId: "pty_1", stream: "stderr", chunk: "new err\n", seq: 4, ts: "2026-11-14T00:00:04Z" },
        ]}
      />,
    );
    expect(screen.getByText(/new err/)).toBeInTheDocument();
  });
});
