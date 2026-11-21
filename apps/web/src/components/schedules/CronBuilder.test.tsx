/**
 * Unit tests for CronBuilder verifying preset selection, human preview, and next 5 runs.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CronBuilder } from "./CronBuilder";

describe("CronBuilder", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders human summary, next 5 runs, and handles preset clicks", () => {
    const onChange = vi.fn();
    render(<CronBuilder value="0 9 * * *" onChange={onChange} locale="en" />);

    expect(screen.getByTestId("cron-human-summary")).toHaveTextContent("Every day at 09:00");
    expect(screen.getByText("Next 5 runs:")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")).toHaveLength(5);

    fireEvent.click(screen.getByRole("button", { name: "Every 15 min" }));
    expect(onChange).toHaveBeenCalledWith("*/15 * * * *");
  });

  it("shows invalid cron alert for malformed expressions", () => {
    render(<CronBuilder value="invalid cron" onChange={vi.fn()} locale="en" />);
    expect(screen.getByRole("alert")).toHaveTextContent("Invalid cron expression");
    expect(screen.queryByText("Next 5 runs:")).not.toBeInTheDocument();
  });
});
