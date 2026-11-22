/**
 * Unit tests for CostBreakdown verifying itemized rows and exact total sum.
 *
 * Purpose: Ensure breakdown total equals the sum of driver amounts.
 * Constraints: Zero `any`, isolated jsdom cleanup, < 100 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CostBreakdown } from "./CostBreakdown";

describe("CostBreakdown", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("displays itemized drivers whose amounts sum to the displayed total", () => {
    render(
      <CostBreakdown
        drivers={[
          { category: "browser", label: "Web search", estimatedUsd: 0.4, sharePct: 40 },
          { category: "media", label: "Slide deck", estimatedUsd: 0.35, sharePct: 35 },
          { category: "llm", label: "Verification", estimatedUsd: 0.25, sharePct: 25 },
        ]}
      />,
    );

    expect(screen.getByTestId("cost-breakdown-total")).toHaveTextContent("$1.00");
    expect(screen.getByText(/Web search/)).toBeInTheDocument();
    expect(screen.getByText(/\(40%\)/)).toBeInTheDocument();
    expect(screen.getByText(/\$0\.35/)).toBeInTheDocument();
  });
});
