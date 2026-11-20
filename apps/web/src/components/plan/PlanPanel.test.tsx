/**
 * Unit tests for PlanPanel covering empty state, live plan_updated SSE events, replay scrubbing, and collapsing.
 *
 * Purpose: Ensure PlanPanel accurately updates todo rows and progress count when task-store receives plan_updated.
 * Constraints: Zero `any`, explicit cleanup, < 140 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { AnyEvent, Plan } from "@agent/contracts";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { PlanPanel } from "./PlanPanel";

function makePlanEvent(seq: number, plan: Plan): AnyEvent {
  return {
    id: `01JEVPLAN${seq}`,
    task_id: "01JTASKPLAN01",
    seq,
    type: "plan_updated",
    ts: "2026-11-14T00:00:00Z",
    payload: { plan },
  };
}

describe("PlanPanel", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders localized empty state in Thai default and English", () => {
    const { rerender } = render(<PlanPanel />);
    expect(screen.getByRole("heading", { name: "แผนการดำเนินงาน" })).toBeInTheDocument();
    expect(screen.getByTestId("plan-progress-count")).toHaveTextContent("0 / 0 รายการ");
    expect(screen.getByText("ยังไม่มีรายการแผนงาน")).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();

    rerender(<PlanPanel locale="en" />);
    expect(screen.getByRole("heading", { name: "Execution Plan" })).toBeInTheDocument();
    expect(screen.getByTestId("plan-progress-count")).toHaveTextContent("0 / 0 items");
    expect(screen.getByText("No plan items yet")).toBeInTheDocument();
  });

  it("updates live checklist and progress count on plan_updated events from task-store", () => {
    render(<PlanPanel locale="en" />);

    act(() => {
      useTaskStore.getState().applyEvent(
        makePlanEvent(1, {
          items: [
            { id: "s1", text: "Gather sources", status: "done" },
            { id: "s2", text: "Analyze metrics", status: "in_progress" },
            { id: "s3", text: "Write report", status: "pending" },
          ],
        }),
      );
    });

    expect(screen.getByTestId("plan-progress-count")).toHaveTextContent("1 / 3 items");
    const progressbar = screen.getByRole("progressbar", { name: "Execution Plan" });
    expect(progressbar).toHaveAttribute("aria-valuenow", "1");
    expect(progressbar).toHaveAttribute("aria-valuemax", "3");
    expect(screen.getByTestId("todo-icon-done")).toBeInTheDocument();
    expect(screen.getByTestId("todo-icon-in_progress")).toBeInTheDocument();
    expect(screen.getByTestId("todo-icon-pending")).toBeInTheDocument();

    act(() => {
      useTaskStore.getState().applyEvent(
        makePlanEvent(2, {
          items: [
            { id: "s1", text: "Gather sources", status: "done" },
            { id: "s2", text: "Analyze metrics", status: "done" },
            { id: "s3", text: "Write report", status: "done" },
          ],
        }),
      );
    });

    expect(screen.getByTestId("plan-progress-count")).toHaveTextContent("3 / 3 items");
    expect(progressbar).toHaveAttribute("aria-valuenow", "3");
    expect(screen.getByTestId("plan-progress-fill")).toHaveClass("bg-success");
  });

  it("reflects historical plan states during replay scrubbing and returns to live state", () => {
    render(<PlanPanel locale="en" />);
    const events: AnyEvent[] = [
      makePlanEvent(1, {
        items: [
          { id: "s1", text: "Step A", status: "in_progress" },
          { id: "s2", text: "Step B", status: "pending" },
        ],
      }),
      makePlanEvent(2, {
        items: [
          { id: "s1", text: "Step A", status: "done" },
          { id: "s2", text: "Step B", status: "blocked" },
        ],
      }),
    ];

    act(() => {
      useTaskStore.getState().loadReplayTimeline(events, 1);
    });
    expect(screen.getByTestId("plan-progress-count")).toHaveTextContent("0 / 2 items");

    act(() => {
      useTaskStore.getState().seekReplay(2);
    });
    expect(screen.getByTestId("plan-progress-count")).toHaveTextContent("1 / 2 items");
    expect(screen.getByTestId("todo-icon-blocked")).toBeInTheDocument();

    act(() => {
      useTaskStore.getState().returnToLive();
    });
    expect(screen.getByTestId("plan-progress-count")).toHaveTextContent("1 / 2 items");
  });

  it("supports prop plan override and collapsible toggle", () => {
    const plan: Plan = {
      items: [{ id: "p1", text: "Verify output", status: "pending" }],
    };
    render(<PlanPanel plan={plan} locale="en" collapsible compact />);

    const toggle = screen.getByRole("button", { name: "Show less" });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Verify output")).toBeInTheDocument();

    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Show more" })).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText("Verify output")).not.toBeInTheDocument();
  });
});
