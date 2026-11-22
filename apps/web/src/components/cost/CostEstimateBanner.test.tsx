/**
 * Unit tests for CostEstimateBanner verifying readability and non-blocking submission.
 *
 * Purpose: Ensure estimate range renders clearly and does not block submit buttons.
 * Constraints: Zero `any`, isolated jsdom cleanup, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CostEstimateBanner } from "./CostEstimateBanner";

describe("CostEstimateBanner", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders readable estimate range without blocking sibling submit button", () => {
    const onAdjust = vi.fn();
    const onSubmit = vi.fn();

    render(
      <div>
        <CostEstimateBanner
          minUsd={0.12}
          likelyUsd={0.25}
          maxUsd={0.4}
          confidence={0.85}
          onAdjustBudget={onAdjust}
        />
        <button type="button" onClick={onSubmit}>
          Submit task
        </button>
      </div>,
    );

    expect(screen.getByText(/Estimated cost: \$0\.25/)).toBeInTheDocument();
    expect(screen.getByText(/\$0\.12 – \$0\.40, 85% confidence/)).toBeInTheDocument();

    const submitBtn = screen.getByRole("button", { name: "Submit task" });
    expect(submitBtn).toBeEnabled();
    fireEvent.click(submitBtn);
    expect(onSubmit).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Adjust budget" }));
    expect(onAdjust).toHaveBeenCalledTimes(1);
  });
});
