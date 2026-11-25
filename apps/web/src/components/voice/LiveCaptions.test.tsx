/**
 * Unit tests for LiveCaptions verifying screen reader ARIA live region.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { LiveCaptions } from "./LiveCaptions";

describe("LiveCaptions", () => {
  afterEach(() => {
    cleanup();
  });

  it("exposes an ARIA polite live region for screen readers", () => {
    render(
      <LiveCaptions
        captions={[
          { id: "c1", speaker: "user", text: "สวัสดีครับ", lang: "th" },
          { id: "c2", speaker: "agent", text: "Hello! How can I help?", lang: "en" },
        ]}
      />,
    );

    const region = screen.getByRole("status", { name: /Live captions/i });
    expect(region).toHaveAttribute("aria-live", "polite");
    expect(region).toHaveAttribute("aria-atomic", "false");
    expect(screen.getByText(/สวัสดีครับ/)).toBeInTheDocument();
    expect(screen.getByText(/Hello! How can I help\?/)).toBeInTheDocument();
  });
});
