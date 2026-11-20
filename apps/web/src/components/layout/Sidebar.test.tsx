/**
 * Unit tests for Sidebar verifying navigation landmarks, collapse toggle, live tasks, and mobile drawer.
 *
 * Purpose: Confirm active route markers, task status updates from task-store, auth footer, and mobile drawer.
 * Constraints: Zero `any`, explicit cleanup, < 180 LOC.
 */

import type { TaskDetailResponse, TaskSummary } from "@agent/contracts";
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { Sidebar } from "./Sidebar";

let mockPathname = "/tasks";

vi.mock("next/navigation", () => ({
  usePathname: () => mockPathname,
}));

const SAMPLE_TASKS: readonly TaskSummary[] = [
  {
    id: "t_1",
    title: "Summarize market report",
    mode: "fast",
    status: "queued",
    spent_usd: "0.02",
    created_at: "2026-11-14T01:00:00Z",
    finished_at: null,
  },
  {
    id: "t_2",
    title: "Build dashboard",
    mode: "deep",
    status: "done",
    spent_usd: "0.45",
    created_at: "2026-11-13T20:00:00Z",
    finished_at: "2026-11-13T20:10:00Z",
  },
];

describe("Sidebar", () => {
  beforeEach(() => {
    mockPathname = "/tasks";
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
    useAuthStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("marks active route link, toggles collapse state, and overlays live execution status", () => {
    const activeDetail: TaskDetailResponse = {
      id: "t_1",
      user_id: "u_1",
      title: "Summarize market report",
      prompt: "Summarize",
      mode: "fast",
      status: "running",
      budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
      spent_usd: "0.05",
      sandbox_id: null,
      created_at: "2026-11-14T01:00:00Z",
      finished_at: null,
      messages: [],
      deliverables: [],
    };
    useTaskStore.getState().setActiveTask(activeDetail);

    render(<Sidebar locale="en" tasks={SAMPLE_TASKS} />);

    expect(screen.getByRole("link", { name: "Tasks" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "New task" })).toHaveAttribute("href", "/");
    expect(screen.getByText("Summarize market report")).toBeInTheDocument();
    expect(screen.getByLabelText("Running")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login");

    const collapseBtn = screen.getByRole("button", { name: "Toggle sidebar" });
    expect(collapseBtn).toHaveAttribute("aria-expanded", "true");
    fireEvent.click(collapseBtn);

    expect(useUiStore.getState().sidebarCollapsed).toBe(true);
    expect(collapseBtn).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Recent tasks")).not.toBeInTheDocument();
  });

  it("loads recent tasks when authenticated and displays user logout controls", async () => {
    useAuthStore.getState().setUser({
      id: "u_1",
      email: "somchai@example.com",
      name: "Somchai",
      locale: "th",
      plan: "pro",
      created_at: "2026-11-10T00:00:00Z",
    });
    const listSpy = vi.spyOn(apiClient, "listTasks").mockResolvedValue({
      items: [SAMPLE_TASKS[1]!],
      next_cursor: null,
      has_more: false,
    });
    const logoutSpy = vi.spyOn(useAuthStore.getState(), "logout").mockResolvedValue();

    render(<Sidebar locale="en" />);

    await waitFor(() => {
      expect(listSpy).toHaveBeenCalledWith({ limit: 15 });
      expect(screen.getByText("Build dashboard")).toBeInTheDocument();
    });

    expect(screen.getByText("Somchai")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Log out" }));
    expect(logoutSpy).toHaveBeenCalled();
  });

  it("renders mobile drawer dialog and invokes onMobileClose on close button", () => {
    const onMobileClose = vi.fn();
    render(<Sidebar locale="en" tasks={[]} mobileOpen onMobileClose={onMobileClose} />);

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getAllByText("No tasks yet").length).toBeGreaterThanOrEqual(1);

    const closeButtons = screen.getAllByRole("button", { name: "Close" });
    fireEvent.click(closeButtons[0]!);
    expect(onMobileClose).toHaveBeenCalledTimes(1);
  });
});
