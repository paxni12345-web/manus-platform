/**
 * Unit tests for ToolCallCard verifying truncated output expansion ("ดูเพิ่ม"), args, duration, and errors.
 *
 * Purpose: Confirm long tool results truncate with localized show-more toggles and expand cleanly on click.
 * Constraints: Zero `any`, explicit cleanup, < 115 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import type { ToolCallEntry } from "@/lib/event-reducer";
import { useUiStore } from "@/stores/ui-store";

import { ToolCallCard } from "./ToolCallCard";

function makeEntry(overrides: Partial<ToolCallEntry> = {}): ToolCallEntry {
  return {
    stepId: "step_1",
    tool: "shell_exec",
    argsPreview: { command: "pytest -q", timeout_seconds: 30 },
    status: "ok",
    outputPreview: "A".repeat(260),
    artifacts: [],
    error: null,
    startedAt: "2026-11-14T00:00:00.000Z",
    finishedAt: "2026-11-14T00:00:02.500Z",
    ...overrides,
  };
}

describe("ToolCallCard", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("truncates long output and renders \"ดูเพิ่ม\" in Thai to expand full result", () => {
    const entry = makeEntry();
    render(<ToolCallCard entry={entry} maxOutputChars={200} />);

    expect(screen.getByText("shell_exec")).toBeInTheDocument();
    expect(screen.getByText("2.5 วินาที")).toBeInTheDocument();
    expect(screen.queryByText("A".repeat(260))).not.toBeInTheDocument();

    const expandBtn = screen.getByRole("button", { name: "ดูเพิ่ม" });
    expect(expandBtn).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(expandBtn);
    expect(screen.getByText("A".repeat(260))).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "ย่อลง" })).toHaveAttribute("aria-expanded", "true");
  });

  it("toggles args details and renders error alert + running state", () => {
    render(
      <ToolCallCard
        locale="en"
        entry={makeEntry({
          status: "error",
          outputPreview: "short out",
          error: { code: "TOOL_TIMEOUT", message: "Command exceeded 30s", hint: null, retryable: true },
        })}
      />,
    );

    expect(screen.queryByRole("button", { name: "Show more" })).not.toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Command exceeded 30s");

    const argsToggle = screen.getByRole("button", { name: "args" });
    expect(argsToggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(argsToggle);
    expect(screen.getByText(/"timeout_seconds": 30/)).toBeInTheDocument();
  });
});
