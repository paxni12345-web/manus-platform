/**
 * Unit tests for CreateApiKeyDialog verifying one-time secret reveal, copy button, and wipe-on-close invariant.
 *
 * Purpose: Ensure newly generated API key secret disappears permanently when the dialog closes.
 * Constraints: Zero `any`, explicit cleanup, < 130 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { CreateApiKeyResponse } from "@agent/contracts";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { CreateApiKeyDialog } from "./CreateApiKeyDialog";

const CREATED_RESPONSE: CreateApiKeyResponse = {
  api_key: {
    id: "01JKEYNEW",
    name: "Prod Worker",
    prefix: "mk_live_abcd",
    scopes: ["tasks:read", "tasks:write"],
    created_at: "2026-11-14T00:00:00Z",
    last_used_at: null,
    revoked_at: null,
  },
  secret: "mk_live_abcd_secret_once_only_xyz",
};

describe("CreateApiKeyDialog", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("creates an API key, displays secret once with copy, and wipes secret when closed", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      writable: true,
      configurable: true,
      value: { writeText },
    });

    const onCreate = vi.fn().mockResolvedValue(CREATED_RESPONSE);
    const onCreated = vi.fn();
    let isOpen = true;
    const onOpenChange = vi.fn((next: boolean) => {
      isOpen = next;
    });

    const { rerender } = render(
      <CreateApiKeyDialog
        open={isOpen}
        onOpenChange={onOpenChange}
        onCreate={onCreate}
        onCreated={onCreated}
        locale="en"
      />,
    );

    const input = screen.getByLabelText("Key name");
    fireEvent.change(input, { target: { value: "Prod Worker" } });
    fireEvent.click(screen.getByRole("button", { name: "Create new key" }));

    await waitFor(() => {
      expect(onCreate).toHaveBeenCalledWith({
        name: "Prod Worker",
        scopes: ["tasks:read", "tasks:write", "files:read"],
      });
      expect(onCreated).toHaveBeenCalledWith(CREATED_RESPONSE);
      expect(screen.getByTestId("created-api-key-secret")).toHaveTextContent(CREATED_RESPONSE.secret);
      expect(screen.getByText("Copy this secret now — it will only be displayed once.")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Copy" }));
    await waitFor(() => {
      expect(writeText).toHaveBeenCalledWith(CREATED_RESPONSE.secret);
      expect(screen.getByRole("button", { name: "Copied" })).toBeInTheDocument();
    });

    const closeButtons = screen.getAllByRole("button", { name: "Close" });
    fireEvent.click(closeButtons[closeButtons.length - 1]!);
    expect(onOpenChange).toHaveBeenCalledWith(false);

    rerender(
      <CreateApiKeyDialog
        open={false}
        onOpenChange={onOpenChange}
        onCreate={onCreate}
        locale="en"
      />,
    );
    rerender(
      <CreateApiKeyDialog
        open={true}
        onOpenChange={onOpenChange}
        onCreate={onCreate}
        locale="en"
      />,
    );

    expect(screen.queryByTestId("created-api-key-secret")).not.toBeInTheDocument();
    expect(screen.queryByText(CREATED_RESPONSE.secret)).not.toBeInTheDocument();
    expect(screen.getByLabelText("Key name")).toHaveValue("");
  });

  it("validates blank key name before submitting", async () => {
    const onCreate = vi.fn();
    render(
      <CreateApiKeyDialog
        open={true}
        onOpenChange={vi.fn()}
        onCreate={onCreate}
        locale="en"
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Create new key" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Invalid input parameters.");
    expect(onCreate).not.toHaveBeenCalled();
  });
});
