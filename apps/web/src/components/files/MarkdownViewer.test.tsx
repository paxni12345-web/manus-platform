/**
 * Unit tests for MarkdownViewer validating XSS filtering, link hardening, and Markdown formatting.
 *
 * Purpose: Ensure script tags, event handlers, and javascript: URIs are stripped cleanly.
 * Constraints: Zero `any`, tests real DOMPurify sanitization output in jsdom, < 75 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { MarkdownViewer } from "./MarkdownViewer";

describe("MarkdownViewer", () => {
  afterEach(() => {
    cleanup();
  });

  it("strips script tags, inline event handlers, and javascript URIs while rendering safe Markdown", () => {
    const payload = [
      "# รายงานสรุป",
      "",
      "<script>window.__xss = true; alert(1);</script>",
      '<img src="https://example.com/chart.png" onerror="alert(2)" alt="Chart" />',
      "",
      "[Unsafe](javascript:alert(3)) | [Reference](https://example.com/docs)",
    ].join("\n");

    const { container } = render(<MarkdownViewer content={payload} title="Summary" />);

    expect(screen.getByRole("heading", { name: "รายงานสรุป" })).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
    expect(container.innerHTML).not.toContain("onerror");
    expect(container.innerHTML).not.toContain("javascript:");

    const safeLink = screen.getByRole("link", { name: "Reference" });
    expect(safeLink).toHaveAttribute("href", "https://example.com/docs");
    expect(safeLink).toHaveAttribute("target", "_blank");
    expect(safeLink).toHaveAttribute("rel", "noopener noreferrer");

    const unsafeAnchor = container.querySelector("a:not([href])");
    expect(unsafeAnchor?.textContent).toBe("Unsafe");
  });

  it("renders localized empty placeholder when content is whitespace or empty", () => {
    const { rerender } = render(<MarkdownViewer content="   " locale="th" />);
    expect(screen.getByText("ไฟล์ Markdown ว่างเปล่า")).toBeInTheDocument();

    rerender(<MarkdownViewer content="" locale="en" />);
    expect(screen.getByText("Empty Markdown document")).toBeInTheDocument();
  });
});
