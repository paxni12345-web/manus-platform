/**
 * Component tests for ApprovalCard covering approve/deny requests and timer expiry locking.
 *
 * Purpose: Verify high-risk approval submission and button lock when countdown hits zero.
 * Constraints: Fake timers restored in afterEach, cleanup between tests, zero `any`.
 */

import "@testing-library/jest-dom/vitest";

import type { ApprovalRequestedPayload } from "@agent/contracts";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApprovalCard } from "@/components/chat/ApprovalCard";
import { apiClient } from "@/lib/api-client";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

function makeApproval(expiresAt: string): ApprovalRequestedPayload {
  return {
    approval_id: "apr-1",
    action: "rm -rf /workspace/tmp-cache",
    risk: "high",
    expires_at: expiresAt,
  };
}

describe("ApprovalCard", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useTaskStore.getState().reset();
    useUiStore.setState({ locale: "en" });
  });

  afterEach(() => {
    vi.useRealTimers();
    cleanup();
  });

  it("submits approval decision via postTaskMessage and displays resolved state", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-11-15T00:00:00Z"));
    const postSpy = vi.spyOn(apiClient, "postTaskMessage").mockResolvedValue({ ok: true });

    render(
      <ApprovalCard
        taskId="t-apr"
        locale="en"
        approval={makeApproval("2026-11-15T00:01:00Z")}
      />,
    );

    expect(screen.getByText("rm -rf /workspace/tmp-cache")).toBeInTheDocument();
    expect(screen.getByText(/High/i)).toBeInTheDocument();

    const approveBtn = screen.getByRole("button", { name: /^Approve$/i });
    const denyBtn = screen.getByRole("button", { name: /^Deny$/i });

    await act(async () => {
      fireEvent.click(approveBtn);
    });

    expect(postSpy).toHaveBeenCalledWith("t-apr", {
      approval_id: "apr-1",
      approved: true,
    });
    expect(screen.getByText("Approved")).toBeInTheDocument();
    expect(approveBtn).toBeDisabled();
    expect(denyBtn).toBeDisabled();
  });

  it("submits denial decision cleanly when Deny is clicked", async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-11-15T00:00:00Z"));
    const postSpy = vi.spyOn(apiClient, "postTaskMessage").mockResolvedValue({ ok: true });

    render(
      <ApprovalCard
        taskId="t-apr"
        locale="en"
        approval={makeApproval("2026-11-15T00:01:00Z")}
      />,
    );

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /^Deny$/i }));
    });

    expect(postSpy).toHaveBeenCalledWith("t-apr", {
      approval_id: "apr-1",
      approved: false,
    });
    expect(screen.getByText("Denied")).toBeInTheDocument();
  });

  it("disables Approve and Deny buttons when countdown expires", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-11-15T00:00:00Z"));

    render(
      <ApprovalCard
        taskId="t-apr"
        locale="en"
        approval={makeApproval("2026-11-15T00:00:03Z")}
      />,
    );

    const approveBtn = screen.getByRole("button", { name: /^Approve$/i });
    const denyBtn = screen.getByRole("button", { name: /^Deny$/i });
    expect(approveBtn).toBeEnabled();
    expect(denyBtn).toBeEnabled();
    expect(screen.getByText("Expires in 3s")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(3000);
    });

    expect(screen.getByText("Approval request expired")).toBeInTheDocument();
    expect(approveBtn).toBeDisabled();
    expect(denyBtn).toBeDisabled();
  });
});
