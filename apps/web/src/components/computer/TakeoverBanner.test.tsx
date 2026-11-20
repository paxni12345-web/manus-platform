/**
 * Component tests for TakeoverBanner verifying visibility on takeover conditions and Continue resolution.
 *
 * Purpose: Confirm CAPTCHA/login waiting_user states trigger the alert banner and Continue dispatches resume.
 * Constraints: Cleanup between tests, zero `any`.
 */

import "@testing-library/jest-dom/vitest";

import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { TakeoverBanner } from "@/components/computer/TakeoverBanner";
import { apiClient } from "@/lib/api-client";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

describe("TakeoverBanner", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useTaskStore.getState().reset();
    useUiStore.setState({ locale: "en" });
  });

  afterEach(() => {
    cleanup();
  });

  it("renders banner when task pauses in waiting_user takeover state and hides after Continue", async () => {
    const postSpy = vi.spyOn(apiClient, "postTaskMessage").mockResolvedValue({ ok: true });

    act(() => {
      useTaskStore.getState().applyEvent({
        id: "e-1",
        seq: 1,
        ts: "2026-11-15T00:00:01Z",
        task_id: "t-takeover",
        type: "ask_user",
        payload: {
          question: "Please solve the CAPTCHA in the browser.",
          options: [],
          allow_free_text: false,
        },
      });
    });

    render(<TakeoverBanner taskId="t-takeover" locale="en" />);

    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("Human assistance needed")).toBeInTheDocument();
    expect(screen.getByText("Please solve the CAPTCHA in the browser.")).toBeInTheDocument();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /^Continue$/i }));
    });

    expect(postSpy).toHaveBeenCalledWith("t-takeover", {
      content: "Continue",
    });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("remains hidden during normal running status or standard approval prompts", () => {
    act(() => {
      useTaskStore.getState().applyEvent({
        id: "e-1",
        seq: 1,
        ts: "2026-11-15T00:00:01Z",
        task_id: "t-run",
        type: "task_started",
        payload: { mode: "fast", prompt_preview: "Working" },
      });
    });

    const { rerender } = render(<TakeoverBanner taskId="t-run" locale="en" />);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();

    act(() => {
      useTaskStore.getState().applyEvent({
        id: "e-2",
        seq: 2,
        ts: "2026-11-15T00:00:02Z",
        task_id: "t-run",
        type: "approval_requested",
        payload: {
          approval_id: "a1",
          action: "rm file",
          risk: "high",
          expires_at: "2026-11-15T00:05:00Z",
        },
      });
    });

    rerender(<TakeoverBanner taskId="t-run" locale="en" />);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
