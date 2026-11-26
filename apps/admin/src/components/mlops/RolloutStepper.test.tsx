import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RolloutStepper } from "./RolloutStepper";

afterEach(cleanup);

describe("RolloutStepper", () => {
  it("disables promote button when live guardrails fail", () => {
    const onPromote = vi.fn();
    const onRollback = vi.fn();

    render(
      <RolloutStepper
        id="ro-1"
        subjectRef="qwen-sft-v2"
        stage="canary"
        guardrails={{
          successRate: 0.82,
          minSuccessRate: 0.95,
          errorRate: 0.12,
          maxErrorRate: 0.05,
        }}
        onPromote={onPromote}
        onRollback={onRollback}
      />,
    );

    const promoteBtn = screen.getByRole("button", { name: "Promote to production" });
    expect(promoteBtn).toBeDisabled();
    expect(screen.getByText("Guardrails Failing")).toBeInTheDocument();

    fireEvent.click(promoteBtn);
    expect(onPromote).not.toHaveBeenCalled();
  });

  it("enables promote button when guardrails pass", () => {
    const onPromote = vi.fn();
    render(
      <RolloutStepper
        id="ro-2"
        subjectRef="qwen-sft-v3"
        stage="shadow"
        guardrails={{
          successRate: 0.98,
          minSuccessRate: 0.95,
          errorRate: 0.01,
          maxErrorRate: 0.05,
        }}
        onPromote={onPromote}
        onRollback={vi.fn()}
      />,
    );

    const promoteBtn = screen.getByRole("button", { name: "Promote to canary" });
    expect(promoteBtn).toBeEnabled();
    fireEvent.click(promoteBtn);
    expect(onPromote).toHaveBeenCalledWith("ro-2", "canary");
  });
});
