/**
 * Unit tests for TaskList verifying pagination load-more, infinite scroll sentinel, and filters.
 *
 * Purpose: Confirm next-page fetching works via IntersectionObserver and button click plus search/status filters.
 * Constraints: Zero `any`, explicit cleanup, < 115 LOC.
 */

import type { TaskSummary } from "@agent/contracts";
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { TaskList } from "./TaskList";

const TASKS: readonly TaskSummary[] = [
  {
    id: "t_1",
    title: "Market analysis",
    mode: "fast",
    status: "done",
    spent_usd: "0.08",
    created_at: "2026-11-15T01:00:00Z",
    finished_at: "2026-11-15T01:02:00Z",
  },
  {
    id: "t_2",
    title: "Build dashboard",
    mode: "deep",
    status: "running",
    spent_usd: "0.31",
    created_at: "2026-11-15T02:00:00Z",
    finished_at: null,
  },
];

describe("TaskList", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("triggers next-page load via Load more button and IntersectionObserver", () => {
    const observerHolder: { cb: ((entries: Array<{ isIntersecting: boolean }>) => void) | null } = {
      cb: null,
    };
    class MockObserver {
      constructor(cb: (entries: Array<{ isIntersecting: boolean }>) => void) {
        observerHolder.cb = cb;
      }
      observe = vi.fn();
      disconnect = vi.fn();
    }
    vi.stubGlobal("IntersectionObserver", MockObserver);

    const onLoadMore = vi.fn();
    render(
      <TaskList
        locale="en"
        tasks={TASKS}
        hasNextPage
        onLoadMore={onLoadMore}
      />,
    );

    expect(screen.getByText("Market analysis")).toBeInTheDocument();
    expect(screen.getByText("Build dashboard")).toBeInTheDocument();

    observerHolder.cb?.([{ isIntersecting: true }]);
    expect(onLoadMore).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Load more" }));
    expect(onLoadMore).toHaveBeenCalledTimes(2);
  });

  it("emits search query, status filter, loading skeleton, and empty example events", () => {
    const onSearchChange = vi.fn();
    const onStatusFilterChange = vi.fn();
    const onSelectExample = vi.fn();

    const { rerender } = render(
      <TaskList
        locale="en"
        tasks={[]}
        search=""
        onSearchChange={onSearchChange}
        statusFilter="all"
        onStatusFilterChange={onStatusFilterChange}
        onSelectExample={onSelectExample}
      />,
    );

    fireEvent.change(screen.getByRole("searchbox", { name: "Search" }), {
      target: { value: "dashboard" },
    });
    expect(onSearchChange).toHaveBeenCalledWith("dashboard");

    fireEvent.click(screen.getByRole("button", { name: "Running" }));
    expect(onStatusFilterChange).toHaveBeenCalledWith("running");

    fireEvent.click(
      screen.getByRole("button", {
        name: "Analyze monthly revenue from a CSV file and generate a bar chart",
      }),
    );
    expect(onSelectExample).toHaveBeenCalledTimes(1);

    rerender(<TaskList locale="en" tasks={[]} isLoading />);
    expect(screen.getByLabelText("Loading...")).toHaveAttribute("aria-busy", "true");
  });
});
