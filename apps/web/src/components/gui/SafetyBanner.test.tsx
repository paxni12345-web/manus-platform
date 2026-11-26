/**
 * Component tests for SafetyBanner verifying accessible aria-live announcements.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SafetyBanner } from "@/components/gui/SafetyBanner";

describe("SafetyBanner", () => {
  afterEach(() => {
    cleanup();
  });

  it("announces safety pause and masking via aria-live region", () => {
    const onAck = vi.fn();
    render(
      <SafetyBanner
        visible={true}
        reason="awaiting_approval"
        detail="Confirm payment action"
        onAcknowledge={onAck}
      />,
    );

    const banner = screen.getByTestId("gui-safety-banner");
    expect(banner).toHaveAttribute("aria-live", "polite");
    expect(banner).toHaveAttribute("aria-atomic", "true");
    expect(banner).toHaveTextContent("awaiting your confirmation");
    expect(banner).toHaveTextContent("Confirm payment action");

    fireEvent.click(screen.getByRole("button", { name: "Acknowledge" }));
    expect(onAck).toHaveBeenCalledTimes(1);
  });
});
