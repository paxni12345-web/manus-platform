import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { KeyRevokeDialog } from "./KeyRevokeDialog";

describe("KeyRevokeDialog", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("blocks revocation until multi-step acknowledgement and exact phrase are entered", () => {
    const onConfirm = vi.fn();
    render(
      <KeyRevokeDialog
        open={true}
        orgName="Acme Corp"
        onConfirm={onConfirm}
        onCancel={vi.fn()}
      />
    );

    const step1Btn = screen.getByRole("button", { name: "Continue to Final Confirmation" });
    expect(step1Btn).toBeDisabled();

    fireEvent.click(screen.getByRole("checkbox"));
    expect(step1Btn).toBeEnabled();
    fireEvent.click(step1Btn);

    const confirmBtn = screen.getByRole("button", { name: "Confirm Key Revocation" });
    expect(confirmBtn).toBeDisabled();

    const input = screen.getByLabelText("Confirmation phrase");
    fireEvent.change(input, { target: { value: "WRONG PHRASE" } });
    expect(confirmBtn).toBeDisabled();
    expect(onConfirm).not.toHaveBeenCalled();

    fireEvent.change(input, { target: { value: "REVOKE AND CRYPTO-SHRED" } });
    expect(confirmBtn).toBeEnabled();
    fireEvent.click(confirmBtn);
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });
});
