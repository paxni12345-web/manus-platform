import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import OrgKeysPage from "./page";

vi.mock("@/lib/api-client", () => ({
  apiClient: { request: vi.fn().mockResolvedValue({}) },
}));

describe("OrgKeysPage", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("requires multi-step typed confirmation before revoking BYOK key", () => {
    render(<OrgKeysPage />);
    fireEvent.click(screen.getByRole("button", { name: "Revoke Key (Crypto-Shred)" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    const step1Btn = screen.getByRole("button", { name: "Continue to Final Confirmation" });
    expect(step1Btn).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.click(step1Btn);

    const confirmBtn = screen.getByRole("button", { name: "Confirm Key Revocation" });
    expect(confirmBtn).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Confirmation phrase"), {
      target: { value: "REVOKE AND CRYPTO-SHRED" },
    });
    expect(confirmBtn).toBeEnabled();
  });
});
