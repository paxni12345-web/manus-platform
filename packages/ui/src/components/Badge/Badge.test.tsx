import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Badge, type BadgeVariant } from "./Badge";

const VARIANTS: BadgeVariant[] = ["neutral", "info", "success", "warning", "danger"];

describe("Badge", () => {
  it.each(VARIANTS)("renders %s variant with icon and text", async (variant) => {
    const { container } = render(<Badge variant={variant}>Status {variant}</Badge>);
    const badge = screen.getByText(`Status ${variant}`).closest("span[data-variant]");
    expect(badge).toHaveAttribute("data-variant", variant);
    const iconWrapper = badge?.querySelector('[aria-hidden="true"]');
    expect(iconWrapper).toBeInTheDocument();
    expect(iconWrapper?.querySelector("svg")).toBeInTheDocument();
    await expectNoA11yViolations(container);
  });

  it("renders custom icon when provided", () => {
    render(
      <Badge variant="info" icon={<span data-testid="custom-icon">*</span>}>
        Custom
      </Badge>,
    );
    expect(screen.getByTestId("custom-icon")).toBeInTheDocument();
    expect(screen.getByText("Custom")).toBeInTheDocument();
  });
});
