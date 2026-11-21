import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Breadcrumb } from "./Breadcrumb";

describe("Breadcrumb", () => {
  it("renders navigation path with aria-current='page' on the current item", async () => {
    const { container } = render(
      <Breadcrumb
        items={[
          { label: "Home", href: "/" },
          { label: "Projects", href: "/projects" },
          { label: "Manus UI" },
        ]}
      />,
    );

    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Home" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "Projects" })).toHaveAttribute("href", "/projects");

    const current = screen.getByText("Manus UI");
    expect(current).toHaveAttribute("aria-current", "page");

    await expectNoA11yViolations(container);
  });

  it("supports clickable non-link breadcrumb items", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();

    render(
      <Breadcrumb
        items={[
          { label: "Root", onClick: onSelect },
          { label: "Current" },
        ]}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Root" }));
    expect(onSelect).toHaveBeenCalledTimes(1);
  });
});
