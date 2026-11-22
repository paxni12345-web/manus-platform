/**
 * Unit tests for BudgetSlider verifying ceiling clamping above accountCeilingUsd.
 *
 * Purpose: Ensure slider never emits or displays values exceeding the account limit.
 * Constraints: Zero `any`, isolated jsdom cleanup, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BudgetSlider } from "./BudgetSlider";

describe("BudgetSlider", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("clamps displayed and emitted budget values at accountCeilingUsd", () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <BudgetSlider
        valueUsd={15}
        minUsd={0.1}
        maxUsd={20}
        accountCeilingUsd={5}
        onChange={onChange}
      />,
    );

    expect(screen.getByTestId("budget-slider-value")).toHaveTextContent("$5.00");
    const slider = screen.getByRole("slider", { name: "Task Budget Cap" });
    expect(slider).toHaveAttribute("max", "5");

    rerender(
      <BudgetSlider
        valueUsd={2}
        minUsd={0.1}
        maxUsd={20}
        accountCeilingUsd={5}
        onChange={onChange}
      />,
    );
    fireEvent.change(slider, { target: { value: "12" } });
    expect(onChange).toHaveBeenCalledWith(5);
  });
});
