/**
 * Unit tests for DataRequestPanel verifying export trigger and re-auth-gated deletion.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DataRequestPanel } from "./DataRequestPanel";

describe("DataRequestPanel", () => {
  afterEach(() => {
    cleanup();
  });

  it("triggers export and requires re-auth password before account deletion", async () => {
    const onExport = vi.fn().mockResolvedValue(undefined);
    const onDeleteAccount = vi.fn().mockResolvedValue(undefined);

    render(<DataRequestPanel onExport={onExport} onDeleteAccount={onDeleteAccount} />);

    fireEvent.click(screen.getByRole("button", { name: "Request export" }));
    await waitFor(() => {
      expect(onExport).toHaveBeenCalledTimes(1);
    });

    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Confirm deletion" }));
    expect(screen.getByRole("alert")).toHaveTextContent(/Re-authentication password is required/);
    expect(onDeleteAccount).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Re-authentication password"), {
      target: { value: "correct-horse-battery" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Confirm deletion" }));

    await waitFor(() => {
      expect(onDeleteAccount).toHaveBeenCalledWith("correct-horse-battery");
    });
  });
});
