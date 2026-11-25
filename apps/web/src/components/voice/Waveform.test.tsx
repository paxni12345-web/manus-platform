/**
 * Unit tests for Waveform honoring prefers-reduced-motion.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Waveform } from "./Waveform";

describe("Waveform", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("disables animation when prefers-reduced-motion is enabled", () => {
    vi.spyOn(window, "matchMedia").mockImplementation((query: string) => ({
      matches: query.includes("prefers-reduced-motion"),
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    }));

    render(<Waveform levels={[0.3, 0.8, 0.5]} speaker="agent" active={true} />);
    const container = screen.getByRole("img", { name: /agent audio waveform/i });
    expect(container).toHaveAttribute("data-reduced-motion", "true");
    expect(container.querySelector(".transition-none")).toBeInTheDocument();
  });
});
