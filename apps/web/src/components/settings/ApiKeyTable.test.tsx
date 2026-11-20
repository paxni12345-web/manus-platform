/**
 * Unit tests for ApiKeyTable verifying metadata rendering, empty/loading states, and revoke confirmation.
 *
 * Purpose: Enforce confirmation dialog before calling onRevoke so keys cannot be revoked accidentally.
 * Constraints: Zero `any`, explicit cleanup, < 130 LOC.
 */

import "@testing-library/jest-dom/vitest";
import type { ApiKeySummary } from "@agent/contracts";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { ApiKeyTable } from "./ApiKeyTable";

const SAMPLE_KEYS: readonly ApiKeySummary[] = [
  {
    id: "01JKEY01",
    name: "CLI Runner",
    prefix: "mk_live_1234",
    scopes: ["tasks:read", "tasks:write"],
    created_at: "2026-11-10T10:00:00Z",
    last_used_at: "2026-11-13T12:00:00Z",
    revoked_at: null,
  },
  {
    id: "01JKEY02",
    name: "Old CI Key",
    prefix: "mk_live_9999",
    scopes: ["tasks:read"],
    created_at: "2026-11-01T10:00:00Z",
    last_used_at: null,
    revoked_at: "2026-11-12T08:00:00Z",
  },
];

describe("ApiKeyTable", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders loading and empty states", () => {
    const onRevoke = vi.fn();
    const { rerender } = render(<ApiKeyTable keys={[]} onRevoke={onRevoke} loading />);
    expect(screen.getByLabelText("กำลังโหลด...")).toHaveAttribute("aria-busy", "true");

    rerender(<ApiKeyTable keys={[]} onRevoke={onRevoke} />);
    expect(screen.getByText("ยังไม่มีคีย์ API")).toBeInTheDocument();
  });

  it("displays key rows and requires modal confirmation before revoking", async () => {
    const onRevoke = vi.fn().mockResolvedValue(undefined);
    render(<ApiKeyTable keys={SAMPLE_KEYS} onRevoke={onRevoke} locale="en" />);

    expect(screen.getByText("CLI Runner")).toBeInTheDocument();
    expect(screen.getByText("mk_live_1234…")).toBeInTheDocument();
    expect(screen.getByText("tasks:write")).toBeInTheDocument();
    expect(screen.getByText("Old CI Key")).toBeInTheDocument();
    expect(screen.getByText("Revoked")).toBeInTheDocument();

    const revokeButtons = screen.getAllByRole("button", { name: "Revoke" });
    expect(revokeButtons).toHaveLength(1);

    fireEvent.click(revokeButtons[0]!);
    expect(onRevoke).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText(/Revoke API key CLI Runner\?/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(onRevoke).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Revoke" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));

    await waitFor(() => {
      expect(onRevoke).toHaveBeenCalledTimes(1);
      expect(onRevoke).toHaveBeenCalledWith("01JKEY01");
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
  });
});
