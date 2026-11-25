/**
 * Unit tests for TranscriptPanel verifying delete removes transcripts completely.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TranscriptPanel } from "./TranscriptPanel";

describe("TranscriptPanel", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("deletes transcripts and reflects empty state after deletion", () => {
    const onDelete = vi.fn();
    const items = [
      { id: "t1", speaker: "user", text: "สวัสดี", ts: "2026-11-25T10:00:00Z" },
      { id: "t2", speaker: "agent", text: "ยินดีครับ", ts: "2026-11-25T10:00:02Z" },
    ];

    const { rerender } = render(
      <TranscriptPanel
        sessionId="vs_1"
        transcripts={items}
        onDeleteAll={onDelete}
      />,
    );

    expect(screen.getByText(/สวัสดี/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Delete/i }));
    expect(onDelete).toHaveBeenCalledWith("vs_1");

    rerender(
      <TranscriptPanel sessionId="vs_1" transcripts={[]} onDeleteAll={onDelete} />,
    );
    expect(screen.queryByText(/สวัสดี/)).not.toBeInTheDocument();
    expect(screen.getByText(/No transcripts available/i)).toBeInTheDocument();
  });
});
