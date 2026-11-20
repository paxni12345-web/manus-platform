/**
 * Unit tests for TaskStatusBadge verifying all 6 TaskStatus states, non-color icons, i18n, and live store updates.
 *
 * Purpose: Ensure WCAG 1.4.1 compliance (icon + color + text) across Thai/English and task-store transitions.
 * Constraints: Zero `any`, explicit cleanup, < 130 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { AnyEvent, TaskStatus } from "@agent/contracts";
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { TaskStatusBadge } from "./TaskStatusBadge";

const ALL_STATUSES: ReadonlyArray<{
  readonly status: TaskStatus;
  readonly enLabel: string;
  readonly thLabel: string;
  readonly expectedClass: string;
}> = [
  { status: "queued", enLabel: "Queued", thLabel: "รอคิว", expectedClass: "text-info" },
  { status: "running", enLabel: "Running", thLabel: "กำลังทำงาน", expectedClass: "text-primary" },
  { status: "waiting_user", enLabel: "Waiting for you", thLabel: "รอผู้ใช้ตอบ", expectedClass: "text-warning" },
  { status: "done", enLabel: "Done", thLabel: "เสร็จสิ้น", expectedClass: "text-success" },
  { status: "failed", enLabel: "Failed", thLabel: "ล้มเหลว", expectedClass: "text-danger" },
  { status: "cancelled", enLabel: "Cancelled", thLabel: "ยกเลิกแล้ว", expectedClass: "text-text-muted" },
];

describe("TaskStatusBadge", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders every TaskStatus with accessible status role, icon, and English label", () => {
    for (const item of ALL_STATUSES) {
      const { unmount } = render(<TaskStatusBadge status={item.status} locale="en" />);
      const badge = screen.getByRole("status", { name: item.enLabel });
      expect(badge).toHaveAttribute("data-status", item.status);
      expect(badge).toHaveClass(item.expectedClass);
      expect(screen.getByText(item.enLabel)).toBeInTheDocument();

      const icon = screen.getByTestId(`status-icon-${item.status}`);
      expect(icon).toHaveAttribute("aria-hidden", "true");
      if (item.status === "running") {
        expect(icon).toHaveClass("motion-safe:animate-spin");
      }
      unmount();
    }
  });

  it("defaults to Thai ('th') labels via ui-store", () => {
    for (const item of ALL_STATUSES) {
      const { unmount } = render(<TaskStatusBadge status={item.status} />);
      expect(screen.getByRole("status", { name: item.thLabel })).toBeInTheDocument();
      expect(screen.getByText(item.thLabel)).toBeInTheDocument();
      unmount();
    }
  });

  it("subscribes to live useTaskStore execution status transitions when status prop is omitted", () => {
    render(<TaskStatusBadge locale="en" />);
    expect(screen.getByRole("status")).toHaveAttribute("data-status", "queued");
    expect(screen.getByText("Queued")).toBeInTheDocument();

    const makeEvent = (seq: number, event: Omit<AnyEvent, "id" | "task_id" | "seq" | "ts">): AnyEvent =>
      ({
        id: `01JEV${seq}`,
        task_id: "01JTASK01",
        seq,
        ts: "2026-11-14T00:00:00Z",
        ...event,
      }) as AnyEvent;

    act(() => {
      useTaskStore.getState().applyEvent(makeEvent(1, { type: "task_started", payload: { mode: "fast" } }));
    });
    expect(screen.getByRole("status")).toHaveAttribute("data-status", "running");

    act(() => {
      useTaskStore.getState().applyEvent(
        makeEvent(2, {
          type: "ask_user",
          payload: { question: "Proceed?", options: ["Yes"], allow_free_text: false },
        }),
      );
    });
    expect(screen.getByRole("status")).toHaveAttribute("data-status", "waiting_user");

    act(() => {
      useTaskStore.getState().applyEvent(
        makeEvent(3, {
          type: "task_done",
          payload: { summary: "All done", deliverables: [], assumptions: [] },
        }),
      );
    });
    expect(screen.getByRole("status")).toHaveAttribute("data-status", "done");
  });

  it("supports compact size='sm' and showIcon={false}", () => {
    render(<TaskStatusBadge status="done" locale="en" size="sm" showIcon={false} />);
    const badge = screen.getByRole("status", { name: "Done" });
    expect(badge).toHaveClass("text-[11px]");
    expect(screen.queryByTestId("status-icon-done")).not.toBeInTheDocument();
  });
});
