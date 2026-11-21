import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Button } from "./Button";

describe("Button", () => {
  it("renders variants, sizes, and handles click", () => {
    const onClick = vi.fn();
    render(
      <Button variant="danger" size="lg" onClick={onClick}>
        Delete
      </Button>,
    );
    const btn = screen.getByRole("button", { name: "Delete" });
    expect(btn).toHaveClass("bg-danger", "h-12");
    fireEvent.click(btn);
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("sets aria-busy and disables interaction when loading", () => {
    const onClick = vi.fn();
    render(
      <Button loading onClick={onClick}>
        Submitting
      </Button>,
    );
    const btn = screen.getByRole("button", { name: "Submitting" });
    expect(btn).toBeDisabled();
    expect(btn).toHaveAttribute("aria-busy", "true");
    fireEvent.click(btn);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("renders icon and supports asChild", () => {
    render(
      <div>
        <Button icon={<span data-testid="btn-icon">*</span>}>With Icon</Button>
        <Button asChild variant="secondary">
          <a href="/docs">Read Docs</a>
        </Button>
      </div>,
    );
    expect(screen.getByTestId("btn-icon")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Read Docs" });
    expect(link).toHaveAttribute("href", "/docs");
    expect(link).toHaveClass("bg-surface");
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <div>
        <Button variant="primary">Save</Button>
        <Button variant="secondary" loading>
          Loading
        </Button>
      </div>,
    );
    await expectNoA11yViolations(container);
  });
});
