import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import AdminRolloutsPage, { type RolloutItem } from "./page";

afterEach(cleanup);

describe("AdminRolloutsPage", () => {
  it("requires two-step confirmation before promoting a rollout stage", () => {
    const initial: RolloutItem[] = [
      {
        id: "ro-1",
        subjectRef: "qwen-sft-v2",
        stage: "shadow",
        guardrails: {
          successRate: 0.98,
          minSuccessRate: 0.95,
          errorRate: 0.01,
          maxErrorRate: 0.05,
        },
      },
    ];

    render(<AdminRolloutsPage initialRollouts={initial} />);

    // Step 1: click promote -> opens confirmation dialog, stage remains shadow
    fireEvent.click(screen.getByRole("button", { name: "Promote to canary" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByText(/Stage: shadow/)).toBeInTheDocument();

    const confirmBtn = screen.getByRole("button", { name: "Confirm Promotion" });
    expect(confirmBtn).toBeDisabled();

    // Step 2: check verification and confirm -> stage transitions to canary
    fireEvent.click(screen.getByRole("checkbox"));
    expect(confirmBtn).toBeEnabled();
    fireEvent.click(confirmBtn);

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByText(/Stage: canary/)).toBeInTheDocument();
  });
});
