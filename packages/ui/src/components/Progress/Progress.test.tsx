import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Progress } from "./Progress";

describe("Progress", () => {
  it("renders determinate bar progress with clamped aria-valuenow", () => {
    render(<Progress value={130} min={0} max={100} label="Upload" showValue />);
    const bar = screen.getByRole("progressbar", { name: "Upload" });
    expect(bar).toHaveAttribute("aria-valuenow", "100");
    expect(bar).toHaveAttribute("aria-valuemin", "0");
    expect(bar).toHaveAttribute("aria-valuemax", "100");
    expect(screen.getByText("100%")).toBeInTheDocument();
  });

  it("omits aria-valuenow when indeterminate", () => {
    render(<Progress indeterminate aria-label="Loading tasks" />);
    const bar = screen.getByRole("progressbar", { name: "Loading tasks" });
    expect(bar).not.toHaveAttribute("aria-valuenow");
  });

  it("renders circular variant with percentage", () => {
    render(<Progress variant="circular" value={42} showValue aria-label="Sync progress" />);
    const bar = screen.getByRole("progressbar", { name: "Sync progress" });
    expect(bar).toHaveAttribute("aria-valuenow", "42");
    expect(screen.getByText("42%")).toBeInTheDocument();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <div>
        <Progress value={60} label="Bar progress" showValue />
        <Progress variant="circular" value={75} label="Circular progress" showValue />
      </div>,
    );
    await expectNoA11yViolations(container);
  });
});
