/**
 * Unit tests for ProposalCard verifying approve, edit, and reject actions.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ProposalCard } from "./ProposalCard";

describe("ProposalCard", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("supports approve, edit, and reject buttons", () => {
    const onApprove = vi.fn();
    const onEdit = vi.fn();
    const onReject = vi.fn();

    render(
      <ProposalCard
        proposal={{
          proposalId: "prop_1",
          kind: "skill",
          title: "Weekly CSV Export",
          summary: "Automate weekly CSV export",
          status: "pending",
          evalDelta: 0.14,
          sourceRuns: ["task_101", "task_102"],
        }}
        onApprove={onApprove}
        onEdit={onEdit}
        onReject={onReject}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: /Approve/i }));
    expect(onApprove).toHaveBeenCalledWith("prop_1");

    fireEvent.click(screen.getByRole("button", { name: /Edit/i }));
    const textarea = screen.getByLabelText("Edit proposal summary");
    fireEvent.change(textarea, { target: { value: "Updated summary" } });
    fireEvent.click(screen.getByRole("button", { name: /Save Edit/i }));
    expect(onEdit).toHaveBeenCalledWith("prop_1", "Updated summary");

    fireEvent.click(screen.getByRole("button", { name: /Reject/i }));
    expect(onReject).toHaveBeenCalledWith("prop_1");
  });
});
