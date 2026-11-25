/**
 * Unit tests for PlanCards verifying active plan highlight and selection callback.
 *
 * Constraints: Zero `any`, explicit Vitest imports, cleanup() in afterEach.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { BillingPlan } from "@/hooks/use-billing";

import { PlanCards } from "./PlanCards";

const SAMPLE_PLANS: BillingPlan[] = [
  {
    id: "free",
    name: "Free",
    monthly_credits: "500",
    monthly_price_usd: "0.00",
    limits: { max_concurrent_tasks: 1 },
    features: ["500 monthly credits"],
  },
  {
    id: "pro",
    name: "Pro",
    monthly_credits: "5000",
    monthly_price_usd: "20.00",
    limits: { max_concurrent_tasks: 5 },
    features: ["5,000 monthly credits", "Priority execution"],
  },
];

describe("PlanCards", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("highlights the current plan and triggers onSelectPlan for non-current plans", () => {
    const onSelect = vi.fn();
    render(<PlanCards plans={SAMPLE_PLANS} currentPlanId="pro" onSelectPlan={onSelect} />);

    const proCard = screen.getByTestId("plan-card-pro");
    const freeCard = screen.getByTestId("plan-card-free");
    expect(proCard).toHaveAttribute("data-current", "true");
    expect(freeCard).toHaveAttribute("data-current", "false");
    expect(screen.getByText("Current Plan")).toBeInTheDocument();

    const activeBtn = screen.getByRole("button", { name: "Active Plan" });
    expect(activeBtn).toBeDisabled();

    const switchBtn = screen.getByRole("button", { name: "Switch to Free" });
    fireEvent.click(switchBtn);
    expect(onSelect).toHaveBeenCalledWith("free");
  });
});
