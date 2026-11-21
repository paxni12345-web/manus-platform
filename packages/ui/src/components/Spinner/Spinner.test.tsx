import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Spinner } from "./Spinner";

describe("Spinner", () => {
  it("renders with role status, aria-busy, and accessible label", () => {
    render(<Spinner label="Loading records" />);
    const status = screen.getByRole("status");
    expect(status).toHaveAttribute("aria-busy", "true");
    expect(status).toHaveTextContent("Loading records");
  });

  it("shows visible label when showLabel is true", () => {
    render(<Spinner label="กำลังโหลดข้อมูล" showLabel />);
    const label = screen.getByText("กำลังโหลดข้อมูล");
    expect(label).not.toHaveClass("sr-only");
  });

  it("has no accessibility violations", async () => {
    const { container } = render(<Spinner label="Loading" showLabel />);
    await expectNoA11yViolations(container);
  });
});
