import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Skeleton } from "./Skeleton";

describe("Skeleton", () => {
  it("renders reduced-motion-aware pulse classes", () => {
    const { container } = render(<Skeleton width={120} height={20} />);
    const el = container.firstChild as HTMLElement;
    expect(el).toHaveClass("motion-safe:animate-pulse", "motion-reduce:animate-none");
    expect(el).toHaveAttribute("aria-hidden", "true");
    expect(el).toHaveStyle({ width: "120px", height: "20px" });
  });

  it("renders multiple text lines and optional status label", () => {
    render(<Skeleton variant="text" lines={3} aria-label="Loading content" />);
    const status = screen.getByRole("status", { name: "Loading content" });
    expect(status.children).toHaveLength(3);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <div>
        <Skeleton variant="circular" width={40} height={40} />
        <Skeleton variant="text" lines={2} aria-label="Loading profile" />
      </div>,
    );
    await expectNoA11yViolations(container);
  });
});
