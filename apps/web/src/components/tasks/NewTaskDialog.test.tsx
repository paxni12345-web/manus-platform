/**
 * Unit tests for NewTaskDialog verifying empty prompt validation and task submission payload.
 *
 * Purpose: Ensure blank prompts are rejected inline while valid prompt/mode/budget dispatches creation.
 * Constraints: Zero `any`, explicit cleanup, < 110 LOC.
 */

import type { TaskResponse } from "@agent/contracts";
import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { NewTaskDialog } from "./NewTaskDialog";

describe("NewTaskDialog", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("rejects blank or whitespace prompt inline without calling createTask", () => {
    const onClose = vi.fn();
    const onCreateTask = vi.fn();

    render(
      <NewTaskDialog
        open
        locale="en"
        onClose={onClose}
        onCreateTask={onCreateTask}
      />,
    );

    fireEvent.change(screen.getByLabelText("Prompt"), { target: { value: "   " } });
    fireEvent.click(screen.getByRole("button", { name: "Start task" }));

    expect(screen.getByRole("alert")).toHaveTextContent("Please enter a task prompt");
    expect(onCreateTask).not.toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();
  });

  it("submits valid prompt, selected mode, and Cost Guard budget then closes", async () => {
    const created: TaskResponse = {
      id: "task_99",
      user_id: "u_1",
      title: "Generate report",
      prompt: "Generate Q4 PDF report",
      mode: "deep",
      status: "queued",
      budget: { max_usd: "2.50", max_steps: 100, max_seconds: 1800 },
      spent_usd: "0.00",
      sandbox_id: null,
      created_at: "2026-11-15T01:00:00Z",
      finished_at: null,
    };
    const onCreateTask = vi.fn().mockResolvedValue(created);
    const onCreated = vi.fn();
    const onClose = vi.fn();

    render(
      <NewTaskDialog
        open
        locale="en"
        onClose={onClose}
        onCreated={onCreated}
        onCreateTask={onCreateTask}
      />,
    );

    fireEvent.change(screen.getByLabelText("Prompt"), {
      target: { value: "Generate Q4 PDF report" },
    });
    fireEvent.click(screen.getByRole("radio", { name: /Deep/i }));
    fireEvent.change(screen.getByLabelText(/Max USD/i), { target: { value: "2.5" } });
    fireEvent.change(screen.getByLabelText(/Max Steps/i), { target: { value: "100" } });
    fireEvent.click(screen.getByRole("button", { name: "Start task" }));

    await waitFor(() => {
      expect(onCreateTask).toHaveBeenCalledWith({
        prompt: "Generate Q4 PDF report",
        mode: "deep",
        attachments: [],
        budget: { max_usd: "2.50", max_steps: 100, max_seconds: 1800 },
      });
      expect(onCreated).toHaveBeenCalledWith(created);
      expect(onClose).toHaveBeenCalled();
    });
  });
});
