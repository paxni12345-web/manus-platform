/**
 * Unit tests for UsageChart verifying accessible SVG aria-label, fallback table caption, loading, and empty states.
 *
 * Purpose: Confirm daily/model/tool cost breakdown charts remain screen-reader accessible via data tables.
 * Constraints: Zero `any`, explicit cleanup, < 130 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { CostBreakdown } from "@agent/contracts";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { UsageChart, type DailyUsagePoint } from "./UsageChart";

describe("UsageChart", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders accessible loading and empty states in Thai default and English", () => {
    const { rerender } = render(<UsageChart loading />);
    expect(screen.getByLabelText("กำลังโหลด...")).toHaveAttribute("aria-busy", "true");

    rerender(<UsageChart breakdown={null} daily={[]} />);
    expect(screen.getByText("ยังไม่มีข้อมูลการใช้งาน")).toBeInTheDocument();

    rerender(<UsageChart breakdown={null} daily={[]} locale="en" />);
    expect(screen.getByText("No usage data yet")).toBeInTheDocument();
  });

  it("renders SVG bar chart with aria-label and accessible fallback table for daily usage", () => {
    const daily: DailyUsagePoint[] = [
      { date: "2026-11-12", costUsd: "0.45", tokensIn: 1200, tokensOut: 400 },
      { date: "2026-11-13", costUsd: "0.80", tokensIn: 2500, tokensOut: 900 },
    ];
    const breakdown: CostBreakdown = {
      total_usd: "1.25",
      per_model: { "claude-sonnet": "1.25" },
      per_tool: {},
      total_tokens_in: 3700,
      total_tokens_out: 1300,
    };

    render(<UsageChart breakdown={breakdown} daily={daily} locale="en" />);

    expect(screen.getByRole("img", { name: "Cost breakdown: $1.25" })).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(table).toBeInTheDocument();
    expect(screen.getByText("Daily cost breakdown table for accessibility")).toBeInTheDocument();
    expect(within(table).getByText("2026-11-12")).toBeInTheDocument();
    expect(within(table).getByText("$0.45")).toBeInTheDocument();
    expect(within(table).getByText("$0.80")).toBeInTheDocument();
    expect(screen.getByText("IN: 3,700")).toBeInTheDocument();
    expect(screen.getByText("OUT: 1,300")).toBeInTheDocument();
  });

  it("renders model and tool breakdown rows when daily points are omitted", () => {
    const breakdown: CostBreakdown = {
      total_usd: "0.35",
      per_model: { "gpt-4.1": "0.25" },
      per_tool: { web_search: "0.10" },
    };

    render(<UsageChart breakdown={breakdown} locale="en" />);

    expect(screen.getByRole("img", { name: "Cost breakdown: $0.35" })).toBeInTheDocument();
    const table = screen.getByRole("table");
    expect(within(table).getByText("gpt-4.1")).toBeInTheDocument();
    expect(within(table).getByText("web_search")).toBeInTheDocument();
    expect(within(table).getByText("$0.25")).toBeInTheDocument();
    expect(within(table).getByText("$0.10")).toBeInTheDocument();
  });
});
