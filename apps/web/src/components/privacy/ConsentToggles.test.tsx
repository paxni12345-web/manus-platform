/**
 * Unit tests for ConsentToggles verifying default-OFF opt-in state and toggle updates.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ConsentToggles } from "./ConsentToggles";

describe("ConsentToggles", () => {
  afterEach(() => {
    cleanup();
  });

  it("defaults all consent toggles to OFF and calls onUpdate on opt-in", async () => {
    const onUpdate = vi.fn().mockResolvedValue({ analytics: true, telemetry: false, marketing: false });
    render(<ConsentToggles onUpdate={onUpdate} />);

    const checkboxes = screen.getAllByRole("checkbox") as HTMLInputElement[];
    expect(checkboxes).toHaveLength(3);
    for (const checkbox of checkboxes) {
      expect(checkbox.checked).toBe(false);
    }

    fireEvent.click(screen.getByLabelText(/Product analytics/i));
    await waitFor(() => {
      expect(onUpdate).toHaveBeenCalledWith({ analytics: true });
    });
  });
});
