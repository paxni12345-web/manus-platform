/**
 * Unit tests for MemberTable verifying RBAC gating, role selection, and removal confirmation.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { OrgMember } from "@/hooks/use-org";

import { MemberTable } from "./MemberTable";

const MEMBERS: readonly OrgMember[] = [
  {
    id: "m-owner",
    user_id: "u-owner",
    email: "owner@acme.com",
    name: "Alice Owner",
    role: "owner",
    joined_at: "2026-10-01T00:00:00Z",
  },
  {
    id: "m-member",
    user_id: "u-member",
    email: "bob@acme.com",
    name: "Bob Member",
    role: "member",
    joined_at: "2026-10-15T00:00:00Z",
  },
];

describe("MemberTable", () => {
  afterEach(() => {
    cleanup();
  });

  it("hides management controls for viewer role", () => {
    render(<MemberTable members={MEMBERS} actorRole="viewer" />);
    expect(screen.getByText("Alice Owner")).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Remove/ })).not.toBeInTheDocument();
  });

  it("enforces canAssignRole for admin (cannot assign owner or remove owner)", () => {
    const onRoleChange = vi.fn();
    const onRemove = vi.fn();
    render(
      <MemberTable
        members={MEMBERS}
        actorRole="admin"
        onRoleChange={onRoleChange}
        onRemove={onRemove}
      />,
    );

    const bobSelect = screen.getByLabelText("Role for bob@acme.com") as HTMLSelectElement;
    const ownerOption = Array.from(bobSelect.options).find((o) => o.value === "owner");
    expect(ownerOption?.disabled).toBe(true);

    expect(screen.queryByLabelText("Role for owner@acme.com")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Remove owner@acme.com")).not.toBeInTheDocument();

    fireEvent.change(bobSelect, { target: { value: "admin" } });
    expect(onRoleChange).toHaveBeenCalledWith("m-member", "admin");
  });

  it("requires confirmation before removing a member", async () => {
    const onRemove = vi.fn().mockResolvedValue(undefined);
    render(<MemberTable members={MEMBERS} actorRole="owner" onRemove={onRemove} />);

    fireEvent.click(screen.getByLabelText("Remove bob@acme.com"));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(onRemove).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));
    await waitFor(() => {
      expect(onRemove).toHaveBeenCalledWith("m-member");
    });
  });
});
