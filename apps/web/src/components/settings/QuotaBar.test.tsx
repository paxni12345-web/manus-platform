/**
 * Unit tests for QuotaBar verifying percentage math, 80%/95% threshold states, and auth-store binding.
 *
 * Purpose: Confirm monthly budget percentage calculation, color/alert transitions, and plan/concurrency display.
 * Constraints: Zero `any`, explicit cleanup, < 130 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { QuotaState } from "@agent/contracts";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useAuthStore } from "@/stores/auth-store";
import { useUiStore } from "@/stores/ui-store";

import { QuotaBar } from "./QuotaBar";

describe("QuotaBar", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    useAuthStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
  });

  it("calculates percentage accurately across normal, 80%, 95%, and >100% bounds", () => {
    const { rerender } = render(<QuotaBar usedUsd="2.50" limitUsd="10.00" locale="en" />);
    expect(screen.getByTestId("quota-percent-badge")).toHaveTextContent("25%");
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "25");
    expect(screen.getByRole("region", { name: "Monthly budget" })).toHaveAttribute("data-quota-level", "normal");
    expect(screen.getByTestId("quota-progress-fill")).toHaveClass("bg-primary");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();

    rerender(<QuotaBar usedUsd="8.00" limitUsd="10.00" locale="en" />);
    expect(screen.getByTestId("quota-percent-badge")).toHaveTextContent("80%");
    expect(screen.getByRole("region", { name: "Monthly budget" })).toHaveAttribute("data-quota-level", "warning");
    expect(screen.getByTestId("quota-progress-fill")).toHaveClass("bg-warning");
    expect(screen.getByRole("status")).toHaveTextContent("80%");

    rerender(<QuotaBar usedUsd="9.50" limitUsd="10.00" locale="en" />);
    expect(screen.getByTestId("quota-percent-badge")).toHaveTextContent("95%");
    expect(screen.getByRole("region", { name: "Monthly budget" })).toHaveAttribute("data-quota-level", "critical");
    expect(screen.getByTestId("quota-progress-fill")).toHaveClass("bg-danger");
    expect(screen.getByRole("alert")).toHaveTextContent("95%");

    rerender(<QuotaBar usedUsd="12.00" limitUsd="10.00" locale="en" />);
    expect(screen.getByTestId("quota-percent-badge")).toHaveTextContent("120%");
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
    expect(screen.getByRole("alert")).toHaveTextContent("Cost Guard limit reached");
  });

  it("handles zero limit safely without NaN and renders auth-store quota in Thai default", () => {
    const { rerender } = render(<QuotaBar usedUsd="1.00" limitUsd="0.00" />);
    expect(screen.getByTestId("quota-percent-badge")).toHaveTextContent("0%");
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "0");

    const quota: QuotaState = {
      plan_name: "pro",
      monthly_limit_usd: "20.00",
      monthly_used_usd: "10.00",
      max_concurrent_tasks: 5,
      active_tasks: 2,
    };
    useAuthStore.getState().setQuota(quota);
    rerender(<QuotaBar />);

    expect(screen.getByTestId("quota-percent-badge")).toHaveTextContent("50%");
    expect(screen.getByText(/แพ็กเกจปัจจุบัน: pro/)).toBeInTheDocument();
    expect(screen.getByText(/งานที่ทำงานพร้อมกัน: 2 \/ 5/)).toBeInTheDocument();
  });
});
