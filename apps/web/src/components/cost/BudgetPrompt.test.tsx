/**
 * Unit tests for BudgetPrompt verifying no implicit/default budget auto-approval.
 *
 * Purpose: Ensure onDecision is never called automatically and requires explicit click.
 * Constraints: Zero `any`, isolated jsdom cleanup, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BudgetPrompt } from "./BudgetPrompt";

describe("BudgetPrompt", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("never auto-approves budget overrun and requires explicit user click", () => {
    const onDecision = vi.fn();
    render(
      <BudgetPrompt
        open={true}
        currentSpendUsd={0.95}
        capUsd={1.0}
        suggestedNewCapUsd={1.5}
        onDecision={onDecision}
      />,
    );

    expect(screen.getByRole("dialog", { name: "Budget limit reached" })).toBeInTheDocument();
    expect(onDecision).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Reduce scope" }));
    expect(onDecision).toHaveBeenCalledWith("reduce_scope");

    fireEvent.click(screen.getByRole("button", { name: "Increase budget to $1.50" }));
    expect(onDecision).toHaveBeenCalledWith("increase_budget", 1.5);
  });
});
