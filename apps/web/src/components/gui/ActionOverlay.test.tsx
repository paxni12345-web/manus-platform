/**
 * Component tests for ActionOverlay ensuring non-blocking pointer-events and safe clamping.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ActionOverlay } from "@/components/gui/ActionOverlay";

describe("ActionOverlay", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders non-blocking overlay that does not intercept pointer events or obscure edges", () => {
    render(
      <ActionOverlay
        action={{ kind: "drag", x: 0, y: 0, toX: 1280, toY: 720, label: "Drag" }}
        viewportWidth={1280}
        viewportHeight={720}
      />,
    );

    const overlay = screen.getByTestId("gui-action-overlay");
    expect(overlay).toHaveClass("pointer-events-none");
    expect(overlay).toHaveAttribute("aria-hidden", "true");

    const ring = screen.getByTestId("gui-action-ring");
    expect(ring).toHaveClass("pointer-events-none");
    // Clamped away from 0% edge so corner UI remains visible
    expect(ring).toHaveStyle({ left: "4%", top: "4%" });
    expect(screen.getByTestId("gui-action-arrow")).toBeInTheDocument();
  });
});
