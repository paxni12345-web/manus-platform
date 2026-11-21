/**
 * Unit tests for ForgetConfirmDialog verifying DELETE confirmation gate for mode="all".
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ForgetConfirmDialog } from "./ForgetConfirmDialog";

describe("ForgetConfirmDialog", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("requires typing DELETE before confirming when mode is all", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    const onOpenChange = vi.fn();

    render(
      <ForgetConfirmDialog
        open={true}
        onOpenChange={onOpenChange}
        mode="all"
        onConfirm={onConfirm}
        locale="en"
      />,
    );

    const confirmBtn = screen.getByRole("button", { name: "Forget All" });
    expect(confirmBtn).toBeDisabled();

    const input = screen.getByLabelText("Type DELETE to confirm");
    fireEvent.change(input, { target: { value: "delete" } });
    expect(confirmBtn).toBeDisabled();

    fireEvent.change(input, { target: { value: "DELETE" } });
    expect(confirmBtn).toBeEnabled();

    fireEvent.click(confirmBtn);
    await waitFor(() => {
      expect(onConfirm).toHaveBeenCalledTimes(1);
      expect(onOpenChange).toHaveBeenCalledWith(false);
    });
  });

  it("allows immediate confirmation when mode is single", async () => {
    const onConfirm = vi.fn().mockResolvedValue(undefined);
    render(
      <ForgetConfirmDialog
        open={true}
        onOpenChange={vi.fn()}
        mode="single"
        itemLabel="Old note"
        onConfirm={onConfirm}
        locale="en"
      />,
    );

    const confirmBtn = screen.getByRole("button", { name: "Delete" });
    expect(confirmBtn).toBeEnabled();
    fireEvent.click(confirmBtn);
    await waitFor(() => expect(onConfirm).toHaveBeenCalledTimes(1));
  });
});
