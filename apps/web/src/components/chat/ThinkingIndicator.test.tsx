/**
 * Unit tests for ThinkingIndicator verifying queued, thinking, running-tool, waiting-user, and terminal states.
 *
 * Purpose: Confirm accessible status updates from both props and useTaskStore execution state.
 */

import "@testing-library/jest-dom/vitest";
import type { TaskDetailResponse } from "@agent/contracts";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { ThinkingIndicator } from "./ThinkingIndicator";

const BASE_TASK: TaskDetailResponse = {
  id: "01JTASK01",
  user_id: "01JUSER01",
  title: "Analyze CSV",
  prompt: "Analyze data",
  mode: "fast",
  status: "queued",
  budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
  spent_usd: "0.00",
  sandbox_id: null,
  created_at: "2026-11-14T00:00:00Z",
  finished_at: null,
  messages: [],
  deliverables: [],
  plan: { items: [] },
  steps: [],
};

describe("ThinkingIndicator", () => {
  beforeEach(() => {
    useTaskStore.getState().reset();
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders queued, thinking, running tool, and waiting-user states via props", () => {
    const { rerender } = render(<ThinkingIndicator status="queued" locale="en" />);
    expect(screen.getByRole("status")).toHaveAttribute("data-state", "queued");
    expect(screen.getByText("Queued")).toBeInTheDocument();

    rerender(<ThinkingIndicator status="running" locale="en" />);
    expect(screen.getByRole("status")).toHaveAttribute("data-state", "thinking");
    expect(screen.getByText("Thinking...")).toBeInTheDocument();

    rerender(<ThinkingIndicator status="running" activeTool="shell_exec" locale="en" />);
    expect(screen.getByRole("status")).toHaveAttribute("data-state", "running_tool");
    expect(screen.getByText("Running shell_exec...")).toBeInTheDocument();

    rerender(<ThinkingIndicator status="waiting_user" locale="th" />);
    expect(screen.getByRole("status")).toHaveAttribute("data-state", "waiting_user");
    expect(screen.getByText("รอการตอบกลับจากคุณ")).toBeInTheDocument();
  });

  it("hides cleanly on terminal states and reacts to live store events", () => {
    useTaskStore.getState().setActiveTask(BASE_TASK);
    render(<ThinkingIndicator locale="en" />);
    expect(screen.getByText("Queued")).toBeInTheDocument();

    act(() => {
      useTaskStore.getState().applyEvent({
        id: "01JEV1",
        task_id: BASE_TASK.id,
        seq: 1,
        type: "task_started",
        ts: "2026-11-14T00:00:01Z",
        payload: { mode: "fast" },
      });
    });
    expect(screen.getByText("Thinking...")).toBeInTheDocument();

    act(() => {
      useTaskStore.getState().applyEvent({
        id: "01JEV2",
        task_id: BASE_TASK.id,
        seq: 2,
        type: "tool_call",
        ts: "2026-11-14T00:00:02Z",
        payload: { step_id: "01JSTEP1", tool: "web_search", args_preview: { query: "ai" } },
      });
    });
    expect(screen.getByText("Running web_search...")).toBeInTheDocument();

    act(() => {
      useTaskStore.getState().applyEvent({
        id: "01JEV3",
        task_id: BASE_TASK.id,
        seq: 3,
        type: "task_done",
        ts: "2026-11-14T00:00:03Z",
        payload: { summary: "Done", deliverables: [], assumptions: [] },
      });
    });
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });
});
