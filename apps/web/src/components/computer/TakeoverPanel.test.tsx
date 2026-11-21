/**
 * Tests for TakeoverPanel verifying take/release control and countdown timer behavior.
 */

import "@testing-library/jest-dom/vitest";

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TakeoverPanel } from "@/components/computer/TakeoverPanel";

describe("TakeoverPanel", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    cleanup();
  });

  it("toggles take/release control and counts down to timeout", async () => {
    const onTakeControl = vi.fn().mockResolvedValue(undefined);
    const onReleaseControl = vi.fn().mockResolvedValue(undefined);
    const onTimeout = vi.fn();

    render(
      <TakeoverPanel
        taskId="t-1"
        durationSeconds={5}
        onTakeControl={onTakeControl}
        onReleaseControl={onReleaseControl}
        onTimeout={onTimeout}
      />,
    );

    expect(screen.getByText("00:05")).toBeInTheDocument();
    expect(screen.getByText("Read-only")).toBeInTheDocument();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Take Control/i }));
    });

    expect(onTakeControl).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: /Release Control/i })).toBeInTheDocument();
    expect(screen.queryByText("Read-only")).not.toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(screen.getByText("00:03")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(3000);
    });
    expect(screen.getByText("00:00")).toBeInTheDocument();
    expect(onTimeout).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: /Take Control/i })).toBeInTheDocument();
  });

  it("releases control manually when Release Control is clicked", async () => {
    const onReleaseControl = vi.fn().mockResolvedValue(undefined);
    render(<TakeoverPanel initialControlling durationSeconds={60} onReleaseControl={onReleaseControl} />);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Release Control/i }));
    });

    expect(onReleaseControl).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: /Take Control/i })).toBeInTheDocument();
  });
});
