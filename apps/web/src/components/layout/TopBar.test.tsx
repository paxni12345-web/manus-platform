/**
 * Unit tests for TopBar verifying task title, live status, budget thresholds, Stop/Share actions, and controls.
 *
 * Purpose: Confirm header displays Cost Guard status warnings and handles cancel/share API interactions.
 * Constraints: Zero `any`, explicit cleanup, < 180 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ToastProvider } from "@/components/ui/Toast";
import { apiClient } from "@/lib/api-client";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

import { TopBar } from "./TopBar";

function stubMatchMedia(): void {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: vi.fn().mockReturnValue({
      matches: true,
      media: "(prefers-color-scheme: dark)",
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }),
  });
}

describe("TopBar", () => {
  beforeEach(() => {
    stubMatchMedia();
    useUiStore.getState().resetUi();
    useTaskStore.getState().reset();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders title, live status badge, Cost Guard threshold classes, and Stop/Share actions", () => {
    const { rerender } = render(
      <ToastProvider>
        <TopBar
          locale="en"
          title="Analyze Q4 data"
          taskId="task_123"
          status="running"
          spentUsd="0.85"
          budgetMaxUsd="1.00"
          onOpenMobileMenu={vi.fn()}
        />
      </ToastProvider>,
    );

    expect(screen.getByText("Analyze Q4 data")).toBeInTheDocument();
    expect(screen.getByText("Running")).toBeInTheDocument();
    const costLabel = screen.getByLabelText("Cost Guard");
    expect(costLabel).toHaveTextContent("$0.85 / $1.00");
    expect(costLabel).toHaveClass("text-warning");
    expect(screen.getByRole("button", { name: /Stop task/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Share" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Toggle sidebar" })).toBeInTheDocument();

    rerender(
      <ToastProvider>
        <TopBar
          locale="en"
          title="Analyze Q4 data"
          taskId="task_123"
          status="done"
          spentUsd="0.96"
          budgetMaxUsd="1.00"
        />
      </ToastProvider>,
    );

    expect(screen.getByLabelText("Cost Guard")).toHaveClass("text-danger");
    expect(screen.queryByRole("button", { name: /Stop task/i })).not.toBeInTheDocument();
  });

  it("invokes cancelTask on Stop and shows error toast when cancellation fails", async () => {
    const cancelSpy = vi
      .spyOn(apiClient, "cancelTask")
      .mockRejectedValueOnce(new Error("network fail"))
      .mockResolvedValueOnce({ task_id: "task_abc", status: "cancelled" });

    render(
      <ToastProvider>
        <TopBar locale="en" title="Run build" taskId="task_abc" status="running" />
      </ToastProvider>,
    );

    const stopBtn = screen.getByRole("button", { name: /Stop task/i });
    fireEvent.click(stopBtn);

    await waitFor(() => {
      expect(cancelSpy).toHaveBeenCalledWith("task_abc");
      expect(screen.getByText("Failed to cancel task")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Stop task/i }));
    await waitFor(() => {
      expect(cancelSpy).toHaveBeenCalledTimes(2);
    });
  });

  it("shares task URL, copies to clipboard, and renders copied toast", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      writable: true,
      configurable: true,
      value: { writeText },
    });
    const shareSpy = vi.spyOn(apiClient, "shareTask").mockResolvedValue({
      token: "tok_9",
      share_url: "/share/tok_9",
      expires_at: null,
    });

    render(
      <ToastProvider>
        <TopBar locale="en" title="Report" taskId="task_9" status="done" />
      </ToastProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Share" }));

    await waitFor(() => {
      expect(shareSpy).toHaveBeenCalledWith("task_9");
      expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/share/tok_9`);
      expect(screen.getByText("Copied")).toBeInTheDocument();
    });
  });
});
