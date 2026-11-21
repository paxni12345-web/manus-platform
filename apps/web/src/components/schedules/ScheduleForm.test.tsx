/**
 * Unit tests for ScheduleForm verifying field validation and submission.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ScheduleForm } from "./ScheduleForm";

describe("ScheduleForm", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("validates required fields and submits valid schedule", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    render(<ScheduleForm onSubmit={onSubmit} locale="en" />);

    fireEvent.click(screen.getByRole("button", { name: "Save schedule" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Schedule name is required.");
    expect(onSubmit).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Schedule name"), {
      target: { value: "Morning Digest" },
    });
    fireEvent.change(screen.getByLabelText("Task prompt"), {
      target: { value: "Summarize overnight alerts" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save schedule" }));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith({
        name: "Morning Digest",
        timezone: "Asia/Bangkok",
        cron: "0 9 * * *",
        prompt: "Summarize overnight alerts",
      });
    });
  });
});
