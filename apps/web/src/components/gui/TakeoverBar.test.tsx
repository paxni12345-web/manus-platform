/**
 * Component tests for TakeoverBar verifying takeover reason display and resume handoff.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { TakeoverBar } from "@/components/gui/TakeoverBar";

describe("TakeoverBar", () => {
  afterEach(() => {
    cleanup();
  });

  it("displays reason and returns control so agent can resume", () => {
    const onPause = vi.fn();
    const onTakeover = vi.fn();
    const onResume = vi.fn();

    const { rerender } = render(
      <TakeoverBar
        state="running"
        onPause={onPause}
        onTakeover={onTakeover}
        onResume={onResume}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Take Over" }));
    expect(onTakeover).toHaveBeenCalledTimes(1);

    rerender(
      <TakeoverBar
        state="takeover_active"
        reason="captcha"
        onPause={onPause}
        onTakeover={onTakeover}
        onResume={onResume}
      />,
    );

    expect(screen.getByTestId("takeover-reason")).toHaveTextContent(
      "CAPTCHA verification required",
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Return Control to Agent" }),
    );
    expect(onResume).toHaveBeenCalledTimes(1);
  });
});
