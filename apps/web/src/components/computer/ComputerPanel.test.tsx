/**
 * Component tests for ComputerPanel verifying tool auto-switching, manual override pause, and resume.
 *
 * Purpose: Confirm tool events switch tabs automatically unless user manually inspects another tab.
 * Constraints: Cleanup between tests, zero `any`.
 */

import "@testing-library/jest-dom/vitest";

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { ComputerPanel } from "@/components/computer/ComputerPanel";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

describe("ComputerPanel", () => {
  beforeEach(() => {
    useTaskStore.getState().reset();
    useUiStore.setState({ locale: "en", computerTab: "terminal" });
  });

  afterEach(() => {
    cleanup();
  });

  it("auto-switches tabs on tool events until user manually clicks a tab, then resumes when requested", () => {
    render(
      <ComputerPanel
        locale="en"
        terminalSlot={<div>Terminal Mock</div>}
        browserSlot={<div>Browser Mock</div>}
        filesSlot={<div>Files Mock</div>}
        previewSlot={<div>Preview Mock</div>}
      />,
    );

    expect(screen.getByRole("tab", { name: /Terminal/i })).toHaveAttribute("aria-selected", "true");

    act(() => {
      useTaskStore.getState().applyEvent({
        id: "e-1",
        seq: 1,
        ts: "2026-11-15T00:00:01Z",
        task_id: "t-comp",
        type: "tool_call",
        payload: {
          step_id: "s1",
          tool: "browser_navigate",
          args_preview: { url: "https://example.com" },
        },
      });
    });

    expect(useUiStore.getState().computerTab).toBe("browser");
    expect(screen.getByRole("tab", { name: /Browser/i })).toHaveAttribute("aria-selected", "true");

    // Manual tab click pauses auto-switching
    fireEvent.click(screen.getByRole("tab", { name: /Files/i }));
    expect(useUiStore.getState().computerTab).toBe("files");
    expect(screen.getByText(/Auto-switch paused/i)).toBeInTheDocument();

    // New shell tool call arrives while paused -> stays on Files
    act(() => {
      useTaskStore.getState().applyEvent({
        id: "e-2",
        seq: 2,
        ts: "2026-11-15T00:00:02Z",
        task_id: "t-comp",
        type: "tool_call",
        payload: {
          step_id: "s2",
          tool: "shell_exec",
          args_preview: { cmd: "ls -la" },
        },
      });
    });

    expect(useUiStore.getState().computerTab).toBe("files");
    expect(screen.getByRole("tab", { name: /Files/i })).toHaveAttribute("aria-selected", "true");

    // Resuming switches immediately to latest active tool tab (Terminal)
    fireEvent.click(screen.getByRole("button", { name: /Resume/i }));
    expect(useUiStore.getState().computerTab).toBe("terminal");
    expect(screen.queryByText(/Auto-switch paused/i)).not.toBeInTheDocument();
  });
});
