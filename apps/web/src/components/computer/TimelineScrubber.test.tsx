/**
 * Component tests for TimelineScrubber covering slider scrubbing, playback controls, and Back-to-Live.
 *
 * Purpose: Ensure scrubbing rewinds store state deterministically and Back to Live restores live mode.
 * Constraints: Cleanup between tests, zero `any`.
 */

import "@testing-library/jest-dom/vitest";

import type { AnyEvent } from "@agent/contracts";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TimelineScrubber } from "@/components/computer/TimelineScrubber";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

function seedTimeline(): readonly AnyEvent[] {
  return [
    {
      id: "e-10",
      seq: 10,
      ts: "2026-11-14T00:00:01Z",
      task_id: "t-scrub",
      type: "task_started",
      payload: { mode: "fast", prompt_preview: "Inspect workspace" },
    },
    {
      id: "e-11",
      seq: 11,
      ts: "2026-11-14T00:00:02Z",
      task_id: "t-scrub",
      type: "terminal_output",
      payload: { session_id: "s1", stream: "stdout", chunk: "echo hi" },
    },
    {
      id: "e-12",
      seq: 12,
      ts: "2026-11-14T00:00:03Z",
      task_id: "t-scrub",
      type: "task_done",
      payload: { summary: "Done", deliverables: [], assumptions: [] },
    },
  ];
}

describe("TimelineScrubber", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useTaskStore.getState().reset();
    useUiStore.setState({ locale: "en" });
  });

  afterEach(() => {
    cleanup();
  });

  it("rewinds task state when dragging the timeline range slider and cycles speed", () => {
    useTaskStore.getState().loadReplayTimeline(seedTimeline(), 12);

    render(<TimelineScrubber taskId="t-scrub" locale="en" />);

    expect(screen.getByText("Event 3 / 3")).toBeInTheDocument();
    expect(useTaskStore.getState().execution.status).toBe("done");
    expect(useTaskStore.getState().execution.terminalLines).toHaveLength(1);

    const slider = screen.getByRole("slider", { name: /Replay mode/i });
    fireEvent.change(slider, { target: { value: "0" } });

    expect(screen.getByText("Event 1 / 3")).toBeInTheDocument();
    expect(useTaskStore.getState().execution.status).toBe("running");
    expect(useTaskStore.getState().execution.terminalLines).toHaveLength(0);

    const speedBtn = screen.getByRole("button", { name: /Playback speed/i });
    expect(speedBtn).toHaveTextContent("1x");
    fireEvent.click(speedBtn);
    expect(speedBtn).toHaveTextContent("2x");
  });

  it("returns to live mode when Back to live is clicked", () => {
    useTaskStore.getState().loadReplayTimeline(seedTimeline(), 11);

    render(<TimelineScrubber taskId="t-scrub" locale="en" />);

    fireEvent.click(screen.getByRole("button", { name: /Back to live/i }));

    expect(useTaskStore.getState().replayMode).toBe("live");
    expect(screen.queryByRole("slider")).not.toBeInTheDocument();
  });
});
