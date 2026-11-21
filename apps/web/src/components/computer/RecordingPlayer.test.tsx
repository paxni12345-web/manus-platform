/**
 * Tests for RecordingPlayer verifying play/pause, seeking, and playback speed selection.
 */

import "@testing-library/jest-dom/vitest";

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { RecordingPlayer } from "@/components/computer/RecordingPlayer";

describe("RecordingPlayer", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    cleanup();
  });

  it("plays, pauses, seeks timeline, and switches playback rate", () => {
    const onSeek = vi.fn();
    render(
      <RecordingPlayer
        durationSeconds={30}
        frames={[{ tsSeconds: 0, src: "data:image/png;base64,FRAME0" }]}
        onSeek={onSeek}
      />,
    );

    expect(screen.getByText("00:00 / 00:30")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Play recording" }));
    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(screen.getByText("00:02 / 00:30")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Pause recording" }));
    fireEvent.change(screen.getByRole("slider", { name: "Recording timeline" }), {
      target: { value: "15" },
    });
    expect(onSeek).toHaveBeenCalledWith(15);
    expect(screen.getByText("00:15 / 00:30")).toBeInTheDocument();

    fireEvent.change(screen.getByRole("combobox", { name: "Playback speed" }), {
      target: { value: "2" },
    });
    expect(screen.getByRole("combobox", { name: "Playback speed" })).toHaveValue("2");
  });
});
