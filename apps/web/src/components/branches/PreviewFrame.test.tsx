/**
 * Unit tests for PreviewFrame verifying strict iframe sandbox isolation.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { PreviewFrame } from "./PreviewFrame";

describe("PreviewFrame", () => {
  afterEach(() => {
    cleanup();
  });

  it("enforces sandbox without allow-same-origin so preview scripts stay isolated", () => {
    render(
      <PreviewFrame
        title="Agent Web App"
        src="https://preview.local/t/token-123"
        port={3000}
      />,
    );

    const iframe = screen.getByTitle("Agent Web App");
    const sandbox = iframe.getAttribute("sandbox") ?? "";
    expect(sandbox).toBe("allow-scripts allow-forms");
    expect(sandbox).not.toContain("allow-same-origin");
    expect(iframe).toHaveAttribute("referrerpolicy", "no-referrer");
  });
});
