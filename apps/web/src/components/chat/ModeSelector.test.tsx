/**
 * Unit tests for ModeSelector verifying default "fast" selection, mode toggling, and keyboard navigation.
 *
 * Purpose: Confirm WAI-ARIA radiogroup behavior, Thai/English descriptions, and disabled state.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ModeSelector } from "./ModeSelector";

describe("ModeSelector", () => {
  afterEach(() => {
    cleanup();
  });

  it("defaults to 'fast' mode with cost description and allows switching to 'deep'", () => {
    const onChange = vi.fn();
    render(<ModeSelector locale="en" onChange={onChange} />);

    const fastRadio = screen.getByRole("radio", { name: /Fast/i });
    const deepRadio = screen.getByRole("radio", { name: /Deep/i });

    expect(fastRadio).toHaveAttribute("aria-checked", "true");
    expect(deepRadio).toHaveAttribute("aria-checked", "false");
    expect(screen.getByText(/Default per-task guard/i)).toBeInTheDocument();

    fireEvent.click(deepRadio);
    expect(onChange).toHaveBeenCalledWith("deep");
    expect(fastRadio).toHaveAttribute("aria-checked", "false");
    expect(deepRadio).toHaveAttribute("aria-checked", "true");
  });

  it("supports keyboard arrow navigation and respects disabled state", () => {
    const onChange = vi.fn();
    const { rerender } = render(<ModeSelector value="fast" onChange={onChange} locale="th" />);

    const fastRadio = screen.getByRole("radio", { name: /เร็ว/i });
    const deepRadio = screen.getByRole("radio", { name: /ลึก/i });

    fastRadio.focus();
    fireEvent.keyDown(fastRadio, { key: "ArrowRight" });
    expect(onChange).toHaveBeenCalledWith("deep");
    expect(document.activeElement).toBe(deepRadio);

    onChange.mockClear();
    rerender(<ModeSelector value="fast" onChange={onChange} disabled locale="th" />);
    fireEvent.click(deepRadio);
    expect(onChange).not.toHaveBeenCalled();
  });
});
