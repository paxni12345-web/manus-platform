/**
 * Unit tests for TodoItemRow verifying all 4 TodoStatus icons, accessibility attributes, and th/en localization.
 *
 * Purpose: Confirm pending, in_progress, done, and blocked states render distinct icons, aria-current, and labels.
 * Constraints: Zero `any`, explicit cleanup, < 110 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { TodoItem, TodoStatus } from "@agent/contracts";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { TodoItemRow } from "./TodoItemRow";

const STATUS_CASES: ReadonlyArray<{
  readonly status: TodoStatus;
  readonly enBadge: string;
  readonly thBadge: string;
}> = [
  { status: "pending", enBadge: "Pending", thBadge: "รอดำเนินการ" },
  { status: "in_progress", enBadge: "In progress", thBadge: "กำลังทำ" },
  { status: "done", enBadge: "Done", thBadge: "เสร็จแล้ว" },
  { status: "blocked", enBadge: "Blocked", thBadge: "ติดขัด" },
];

describe("TodoItemRow", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders distinct accessible icons, status badges, and aria-current for all 4 statuses", () => {
    for (const entry of STATUS_CASES) {
      const item: TodoItem = {
        id: `todo-${entry.status}`,
        text: `Step for ${entry.status}`,
        status: entry.status,
      };
      const { unmount } = render(
        <ul>
          <TodoItemRow item={item} index={0} locale="en" />
        </ul>,
      );

      const row = screen.getByRole("listitem", {
        name: `1. Step for ${entry.status} (${entry.enBadge})`,
      });
      expect(row).toHaveAttribute("data-status", entry.status);
      expect(row).toHaveAttribute("data-todo-id", item.id);

      if (entry.status === "in_progress") {
        expect(row).toHaveAttribute("aria-current", "step");
      } else {
        expect(row).not.toHaveAttribute("aria-current");
      }

      const icon = screen.getByTestId(`todo-icon-${entry.status}`);
      expect(icon).toHaveAttribute("aria-hidden", "true");

      if (entry.status === "in_progress") {
        expect(icon).toHaveClass("motion-safe:animate-spin");
      }
      if (entry.status === "done") {
        expect(screen.getByText(item.text)).toHaveClass("line-through");
      }
      if (entry.status === "blocked") {
        expect(icon).toHaveClass("text-danger");
      }

      expect(screen.getByText(entry.enBadge)).toBeInTheDocument();
      unmount();
    }
  });

  it("renders Thai status badges by default via ui-store", () => {
    for (const entry of STATUS_CASES) {
      const item: TodoItem = { id: `th-${entry.status}`, text: "ตรวจข้อมูล", status: entry.status };
      const { unmount } = render(
        <ul>
          <TodoItemRow item={item} />
        </ul>,
      );
      expect(screen.getByText(entry.thBadge)).toBeInTheDocument();
      unmount();
    }
  });
});
