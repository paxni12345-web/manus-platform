/**
 * Unit tests for TaskListItem verifying task metadata rendering and navigation link targets.
 *
 * Purpose: Confirm TaskListItem links cleanly to `/tasks/[id]` and shows status, mode, time, and cost.
 * Constraints: Zero `any`, explicit cleanup, < 70 LOC.
 */

import type { TaskSummary } from "@agent/contracts";
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { TaskListItem } from "./TaskListItem";

const SAMPLE_TASK: TaskSummary = {
  id: "task_42",
  title: "Analyze sales spreadsheet",
  mode: "deep",
  status: "running",
  spent_usd: "0.24",
  created_at: "2026-11-15T01:00:00Z",
  finished_at: null,
};

describe("TaskListItem", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders title, mode, spent USD, status badge, and navigates to /tasks/[id]", () => {
    const onSelect = vi.fn();
    render(
      <ul>
        <TaskListItem task={SAMPLE_TASK} selected onSelect={onSelect} locale="en" />
      </ul>,
    );

    const link = screen.getByRole("link", { name: /Analyze sales spreadsheet/i });
    expect(link).toHaveAttribute("href", "/tasks/task_42");
    expect(link).toHaveAttribute("aria-current", "page");
    expect(screen.getByText("Deep")).toBeInTheDocument();
    expect(screen.getByText("$0.24")).toBeInTheDocument();
    expect(screen.getByText("Running")).toBeInTheDocument();

    fireEvent.click(link);
    expect(onSelect).toHaveBeenCalledWith(SAMPLE_TASK);
  });
});
