/**
 * Unit tests for CodeViewer covering Shiki highlighting, line numbers, copy, and plain fallback.
 *
 * Purpose: Verify unknown languages degrade safely to plain mode and known grammars render tokens.
 * Constraints: Zero `any`, tests normalizeCodeLanguage and UI interactions, < 90 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CodeViewer, normalizeCodeLanguage } from "./CodeViewer";

describe("CodeViewer", () => {
  afterEach(() => {
    cleanup();
  });

  it("falls back unknown languages to plain text without calling async highlighter", () => {
    const highlighter = vi.fn();
    expect(normalizeCodeLanguage("nonexistent-custom-lang")).toBe("text");

    const { container } = render(
      <CodeViewer
        code={"line one\nline two"}
        language="nonexistent-custom-lang"
        filename="notes.unknown"
        highlighter={highlighter}
        locale="en"
      />,
    );

    const root = container.firstElementChild;
    expect(root).toHaveAttribute("data-language", "text");
    expect(screen.getByText("plain")).toBeInTheDocument();
    expect(screen.getByText("1")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.getByText("line one")).toBeInTheDocument();
    expect(highlighter).not.toHaveBeenCalled();
  });

  it("highlights recognized languages, renders token colors, and copies code to clipboard", async () => {
    const writeText = vi.fn(async () => undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText },
    });

    const highlighter = vi.fn(async () => [
      [
        { content: "const", color: "#d73a49" },
        { content: " x = 1;" },
      ],
    ]);

    const { container } = render(
      <CodeViewer
        code="const x = 1;"
        filename="index.ts"
        highlighter={highlighter}
        locale="en"
      />,
    );

    expect(container.firstElementChild).toHaveAttribute("data-language", "typescript");
    await waitFor(() => {
      expect(highlighter).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByText("const")).toHaveStyle({ color: "rgb(215, 58, 73)" });

    fireEvent.click(screen.getByRole("button", { name: "Copy" }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith("const x = 1;");
      expect(screen.getByRole("button", { name: "Copied" })).toBeInTheDocument();
    });
  });
});
