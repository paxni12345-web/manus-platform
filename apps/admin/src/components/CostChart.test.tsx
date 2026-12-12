import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CostChart } from "./CostChart";

describe("CostChart", () => {
  it("computes accurate total cost and toggles fallback table", () => {
    render(
      <CostChart
        data={[
          { date: "2026-11-24", model: "claude-3.7", cost_usd: "12.50", tokens_in: 1000, tokens_out: 500 },
          { date: "2026-11-25", model: "gpt-4o", cost_usd: "7.25", tokens_in: 800, tokens_out: 300, anomaly: true },
        ]}
      />,
    );

    expect(screen.getByTestId("cost-total")).toHaveTextContent("$19.75");
    expect(screen.getByText("Anomaly")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Show fallback table" }));
    expect(screen.getByRole("table")).toBeInTheDocument();
  });
});
