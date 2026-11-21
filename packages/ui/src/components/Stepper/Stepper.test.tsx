import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Stepper } from "./Stepper";

const steps = [
  { id: "s1", title: "Details", content: "Step 1 content" },
  { id: "s2", title: "Settings", content: "Step 2 content" },
  { id: "s3", title: "Finish", content: "Step 3 content" },
];

describe("Stepper", () => {
  it("navigates forward and backward with Next/Previous and calls onComplete", () => {
    const onStepChange = vi.fn();
    const onComplete = vi.fn();
    render(<Stepper steps={steps} onStepChange={onStepChange} onComplete={onComplete} />);

    expect(screen.getByText("Step 1 content")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Step 2 content")).toBeInTheDocument();
    expect(onStepChange).toHaveBeenCalledWith(1);

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Step 3 content")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Complete" }));
    expect(onComplete).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(screen.getByText("Step 2 content")).toBeInTheDocument();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(<Stepper steps={steps} defaultStep={1} />);
    await expectNoA11yViolations(container);
  });
});
