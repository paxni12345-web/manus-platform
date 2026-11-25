import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApprovalInbox, type MultiApprovalItem } from "./ApprovalInbox";

describe("ApprovalInbox", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("hides approve button from the requester of an approval request", () => {
    const onApprove = vi.fn();
    const items: MultiApprovalItem[] = [
      {
        request_id: "req-own",
        action: "revoke_key",
        requested_by: "admin-1",
        required_approvals: 2,
        approvers: [],
        state: "pending",
      },
      {
        request_id: "req-other",
        action: "rotate_key",
        requested_by: "admin-2",
        required_approvals: 2,
        approvers: [],
        state: "pending",
      },
    ];

    render(
      <ApprovalInbox currentUserId="admin-1" requests={items} onApprove={onApprove} />
    );

    const buttons = screen.getAllByRole("button", { name: "Approve" });
    expect(buttons).toHaveLength(1);
    const [firstBtn] = buttons;
    expect(firstBtn).toBeDefined();
    if (firstBtn) fireEvent.click(firstBtn);
    expect(onApprove).toHaveBeenCalledWith("req-other");
  });
});
