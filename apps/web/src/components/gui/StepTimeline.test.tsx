/**
 * Component tests for StepTimeline verifying step selection and thumbnail rendering.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { StepTimeline } from "@/components/gui/StepTimeline";

describe("StepTimeline", () => {
  afterEach(() => {
    cleanup();
  });

  it("navigates to clicked step", () => {
    const onSelectStep = vi.fn();
    render(
      <StepTimeline
        steps={[
          {
            id: "s0",
            stepIndex: 0,
            actionKind: "open_app",
            ok: true,
            thumbnailUrl: "/thumb-0.png",
          },
          { id: "s1", stepIndex: 1, actionKind: "click", ok: true },
        ]}
        selectedStepIndex={0}
        onSelectStep={onSelectStep}
      />,
    );

    expect(screen.getByAltText("Step 0 thumbnail")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Step 1: click/i }));
    expect(onSelectStep).toHaveBeenCalledWith(1);
  });
});
