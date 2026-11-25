/**
 * Unit tests for TimeTravelSlider verifying scrubbing updates displayed step state.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TimeTravelSlider, type TimelineStep } from "./TimeTravelSlider";

const STEPS: TimelineStep[] = [
  {
    step_seq: 1,
    snapshot_id: "snap_1",
    tool_name: "file_write",
    label: "Created index.html",
    thumbnailUrl: "/thumbs/1.png",
  },
  {
    step_seq: 2,
    snapshot_id: "snap_2",
    tool_name: "shell_exec",
    label: "Ran build",
    thumbnailUrl: "/thumbs/2.png",
  },
];

describe("TimeTravelSlider", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("updates displayed state when sliding to another step", () => {
    const onChangeStep = vi.fn();
    const { rerender } = render(
      <TimeTravelSlider
        steps={STEPS}
        currentStep={1}
        onChangeStep={onChangeStep}
      />,
    );

    expect(screen.getByText("Created index.html")).toBeInTheDocument();
    expect(screen.getByText(/Step 1 · file_write/)).toBeInTheDocument();

    const slider = screen.getByRole("slider", { name: /Step timeline slider/i });
    fireEvent.change(slider, { target: { value: "1" } });
    expect(onChangeStep).toHaveBeenCalledWith(2, STEPS[1]);

    rerender(
      <TimeTravelSlider
        steps={STEPS}
        currentStep={2}
        onChangeStep={onChangeStep}
      />,
    );
    expect(screen.getByText("Ran build")).toBeInTheDocument();
    expect(screen.getByText(/Step 2 · shell_exec/)).toBeInTheDocument();
  });
});
