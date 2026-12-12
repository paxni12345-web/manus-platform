import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TaskInspector, type TimelineEntry } from "./TaskInspector";

describe("TaskInspector", () => {
  it("handles large timelines via virtualization without freezing and filters cleanly", () => {
    const entries: TimelineEntry[] = Array.from({ length: 1000 }, (_, i) => ({
      id: `entry-${i}`,
      kind: i % 2 === 0 ? "step" : "event",
      title: i === 777 ? "Special Needle Step" : `Execution step ${i}`,
      status: "completed",
      timestamp: "2026-11-25T10:00:00Z",
      durationMs: 120,
      costUsd: "0.002",
    }));

    const onSelect = vi.fn();
    render(<TaskInspector entries={entries} onSelect={onSelect} />);

    expect(screen.getByText("1000 / 1000 entries")).toBeInTheDocument();

    const search = screen.getByLabelText("Search timeline");
    fireEvent.change(search, { target: { value: "Needle" } });

    expect(screen.getByText("1 / 1000 entries")).toBeInTheDocument();
    const item = screen.getByText("Special Needle Step");
    fireEvent.click(item);
    expect(onSelect).toHaveBeenCalledWith(expect.objectContaining({ id: "entry-777" }));
  });
});
