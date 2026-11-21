/**
 * Unit tests for InviteDialog verifying email validation and invite submission.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { InviteDialog } from "./InviteDialog";

describe("InviteDialog", () => {
  afterEach(() => {
    cleanup();
  });

  it("validates email before submitting", () => {
    const onInvite = vi.fn();
    render(
      <InviteDialog open onOpenChange={vi.fn()} actorRole="owner" onInvite={onInvite} />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Send Invite" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Email address is required.");
    expect(onInvite).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "not-an-email" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send Invite" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Please enter a valid email address.");
    expect(onInvite).not.toHaveBeenCalled();
  });

  it("submits valid email and role and closes dialog", async () => {
    const onInvite = vi.fn().mockResolvedValue({ id: "m-1" });
    const onOpenChange = vi.fn();
    render(
      <InviteDialog open onOpenChange={onOpenChange} actorRole="owner" onInvite={onInvite} />,
    );

    fireEvent.change(screen.getByLabelText("Email address"), {
      target: { value: "  newuser@acme.com  " },
    });
    fireEvent.change(screen.getByLabelText("Role"), { target: { value: "admin" } });
    fireEvent.click(screen.getByRole("button", { name: "Send Invite" }));

    await waitFor(() => {
      expect(onInvite).toHaveBeenCalledWith({ email: "newuser@acme.com", role: "admin" });
      expect(onOpenChange).toHaveBeenCalledWith(false);
    });
  });
});
