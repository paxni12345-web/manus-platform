import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DlqTable } from "./DlqTable";

describe("DlqTable", () => {
  it("calls onReplay with entry id when Replay button is clicked", () => {
    const onReplay = vi.fn();
    render(
      <DlqTable
        entries={[
          {
            id: "dlq_1",
            queue: "task.run",
            task_id: "task_99",
            error_message: "Worker timeout",
            attempts: 3,
            failed_at: "2026-11-25T09:00:00Z",
          },
        ]}
        onReplay={onReplay}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Replay" }));
    expect(onReplay).toHaveBeenCalledWith("dlq_1");
  });
});
