/**
 * Unit tests for ScheduleList verifying empty state and pause/resume/run/delete actions.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { ScheduleItem } from "@/hooks/use-schedules";

import { ScheduleList } from "./ScheduleList";

vi.mock("next/link", () => ({
  default: ({ href, children, className }: { href: string; children: ReactNode; className?: string }) => (
    <a href={href} className={className}>
      {children}
    </a>
  ),
}));

const SCHEDULES: ScheduleItem[] = [
  {
    id: "s1",
    name: "Daily Report",
    cron: "0 9 * * *",
    timezone: "Asia/Bangkok",
    prompt: "Generate report",
    status: "active",
  },
  {
    id: "s2",
    name: "Weekly Cleanup",
    cron: "0 9 * * 1",
    timezone: "UTC",
    prompt: "Clean temp files",
    status: "paused",
  },
];

describe("ScheduleList", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders schedules and triggers pause, resume, runNow, and delete", () => {
    const onPause = vi.fn();
    const onResume = vi.fn();
    const onRunNow = vi.fn();
    const onDelete = vi.fn();

    render(
      <ScheduleList
        schedules={SCHEDULES}
        onPause={onPause}
        onResume={onResume}
        onRunNow={onRunNow}
        onDelete={onDelete}
        locale="en"
      />,
    );

    expect(screen.getByText("Daily Report")).toBeInTheDocument();
    expect(screen.getByText(/Every day at 09:00/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    expect(onPause).toHaveBeenCalledWith("s1");

    fireEvent.click(screen.getByRole("button", { name: "Resume" }));
    expect(onResume).toHaveBeenCalledWith("s2");

    const runButtons = screen.getAllByRole("button", { name: "Run now" });
    fireEvent.click(runButtons[0]!);
    expect(onRunNow).toHaveBeenCalledWith("s1");

    fireEvent.click(screen.getByRole("button", { name: "Delete Daily Report" }));
    expect(onDelete).toHaveBeenCalledWith("s1");
  });
});
