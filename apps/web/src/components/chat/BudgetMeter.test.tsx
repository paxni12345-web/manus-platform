/**
 * Unit tests for BudgetMeter covering Cost Guard defaults, 80% amber / 95% red thresholds, and live store warnings.
 *
 * Purpose: Verify accurate threshold color switching, ARIA alert/status announcements, and multi-dimension limits.
 * Constraints: Zero `any`, explicit cleanup, < 150 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { AnyEvent } from "@agent/contracts";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { BudgetMeter } from "./BudgetMeter";

describe("BudgetMeter", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders default Cost Guard limits ($1.00 / 80 steps / 30 min) in normal state", () => {
    render(<BudgetMeter locale="en" />);

    const meter = screen.getByRole("region", { name: "Cost Guard" });
    expect(meter).toHaveAttribute("data-budget-level", "normal");
    expect(screen.getByText("Spent $0.00 / $1.00")).toBeInTheDocument();
    expect(screen.getByText("0 / 80 steps")).toBeInTheDocument();
    expect(screen.getByText("30m / 30m")).toBeInTheDocument();
    expect(screen.getByText(/\$1\.00 USD · 80 steps · 30 min/)).toBeInTheDocument();

    const fill = screen.getByTestId("budget-progress-fill");
    expect(fill).toHaveClass("bg-primary");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("switches to amber warning at >= 80% and red critical at >= 95%", () => {
    const { rerender } = render(<BudgetMeter spentUsd="0.79" maxUsd="1.00" locale="en" />);
    expect(screen.getByRole("region", { name: "Cost Guard" })).toHaveAttribute("data-budget-level", "normal");
    expect(screen.getByTestId("budget-progress-fill")).toHaveClass("bg-primary");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();

    rerender(<BudgetMeter spentUsd="0.80" maxUsd="1.00" locale="en" />);
    expect(screen.getByRole("region", { name: "Cost Guard" })).toHaveAttribute("data-budget-level", "warning");
    expect(screen.getByTestId("budget-progress-fill")).toHaveClass("bg-warning");
    expect(screen.getByRole("status")).toHaveTextContent("Budget reached 80% of limit ($0.80 / $1.00)");

    rerender(<BudgetMeter spentUsd="0.94" maxUsd="1.00" locale="en" />);
    expect(screen.getByRole("region", { name: "Cost Guard" })).toHaveAttribute("data-budget-level", "warning");
    expect(screen.getByTestId("budget-progress-fill")).toHaveClass("bg-warning");

    rerender(<BudgetMeter spentUsd="0.95" maxUsd="1.00" locale="en" />);
    expect(screen.getByRole("region", { name: "Cost Guard" })).toHaveAttribute("data-budget-level", "critical");
    expect(screen.getByTestId("budget-progress-fill")).toHaveClass("bg-danger");
    expect(screen.getByRole("alert")).toHaveTextContent("Budget nearly exhausted (95%): $0.95 / $1.00");

    rerender(<BudgetMeter spentUsd="1.00" maxUsd="1.00" locale="en" />);
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
    expect(screen.getByRole("alert")).toHaveTextContent("Cost Guard limit reached");
  });

  it("triggers 80% warning and 95% critical states from step or time limits too", () => {
    const { rerender } = render(
      <BudgetMeter spentUsd="0.10" maxUsd="1.00" stepsUsed={64} maxSteps={80} locale="th" />,
    );
    expect(screen.getByRole("region", { name: "Cost Guard" })).toHaveAttribute("data-budget-level", "warning");
    expect(screen.getByText("64 / 80 ขั้น")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("ใช้งบประมาณถึง 80%");

    rerender(
      <BudgetMeter
        spentUsd="0.10"
        maxUsd="1.00"
        stepsUsed={10}
        maxSteps={80}
        elapsedSeconds={1710}
        maxSeconds={1800}
        locale="en"
      />,
    );
    expect(screen.getByRole("region", { name: "Cost Guard" })).toHaveAttribute("data-budget-level", "critical");
    expect(screen.getByTestId("budget-progress-fill")).toHaveClass("bg-danger");
    expect(screen.getByText("1m 30s / 30m")).toBeInTheDocument();
  });

  it("updates live when useTaskStore receives tool_call and budget_warning SSE events", () => {
    render(<BudgetMeter locale="en" />);

    const makeEvent = (seq: number, event: Omit<AnyEvent, "id" | "task_id" | "seq" | "ts">): AnyEvent =>
      ({
        id: `01JEV${seq}`,
        task_id: "01JTASK02",
        seq,
        ts: "2026-11-14T00:00:00Z",
        ...event,
      }) as AnyEvent;

    act(() => {
      useTaskStore.getState().applyEvents([
        makeEvent(1, { type: "tool_call", payload: { step_id: "01JSTEP1", tool: "shell_exec", args_preview: {} } }),
        makeEvent(2, {
          type: "budget_warning",
          payload: { pct: 80, spent_usd: "0.80", limit_usd: "1.00" },
        }),
      ]);
    });

    expect(screen.getByText("1 / 80 steps")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Cost Guard" })).toHaveAttribute("data-budget-level", "warning");
    expect(screen.getByRole("status")).toHaveTextContent("80%");

    act(() => {
      useTaskStore.getState().applyEvent(
        makeEvent(3, {
          type: "budget_warning",
          payload: { pct: 95, spent_usd: "0.96", limit_usd: "1.00" },
        }),
      );
    });

    expect(screen.getByRole("region", { name: "Cost Guard" })).toHaveAttribute("data-budget-level", "critical");
    expect(screen.getByRole("alert")).toHaveTextContent("96%");
    expect(screen.getByText("Spent $0.96 / $1.00")).toBeInTheDocument();
  });
});
