import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import AdminPayoutsPage, { type PayoutQueueItem } from "./page";

afterEach(cleanup);

describe("AdminPayoutsPage", () => {
  it("requires two approvers for payouts above the $500 threshold", () => {
    const initial: PayoutQueueItem[] = [
      {
        id: "pay-high",
        creatorId: "creator-1",
        amountUsd: 1200,
        approvers: [],
        status: "pending",
      },
    ];

    const { rerender } = render(
      <AdminPayoutsPage currentAdminId="admin-1" initialPayouts={initial} />,
    );

    const btn = screen.getByRole("button", { name: "Approve Payout" });
    fireEvent.click(btn);
    expect(screen.getByText(/Approvals: 1\/2 · Status: pending/)).toBeInTheDocument();

    // Same admin clicking again cannot satisfy two-person approval
    fireEvent.click(btn);
    expect(screen.getByText(/Approvals: 1\/2 · Status: pending/)).toBeInTheDocument();

    // A second distinct admin approves and completes dual approval
    rerender(
      <AdminPayoutsPage currentAdminId="admin-2" initialPayouts={initial} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Approve Payout" }));
    expect(screen.getByText(/Approvals: 2\/2 · Status: approved/)).toBeInTheDocument();
  });
});
