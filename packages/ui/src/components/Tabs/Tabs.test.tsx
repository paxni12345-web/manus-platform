import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Tabs } from "./Tabs";

const items = [
  { id: "one", label: "Tab One", content: "Panel One" },
  { id: "two", label: "Tab Two", content: "Panel Two" },
  { id: "three", label: "Tab Three", content: "Panel Three", disabled: true },
  { id: "four", label: "Tab Four", content: "Panel Four" },
];

describe("Tabs", () => {
  it("uses roving tabindex and switches tabs with arrow keys", () => {
    render(<Tabs items={items} defaultValue="one" />);
    const tabOne = screen.getByRole("tab", { name: "Tab One" });
    const tabTwo = screen.getByRole("tab", { name: "Tab Two" });
    const tabFour = screen.getByRole("tab", { name: "Tab Four" });

    expect(tabOne).toHaveAttribute("tabindex", "0");
    expect(tabTwo).toHaveAttribute("tabindex", "-1");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Panel One");

    tabOne.focus();
    fireEvent.keyDown(tabOne, { key: "ArrowRight" });
    expect(tabTwo).toHaveFocus();
    expect(tabTwo).toHaveAttribute("aria-selected", "true");
    expect(tabTwo).toHaveAttribute("tabindex", "0");
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Panel Two");

    // Skips disabled Tab Three
    fireEvent.keyDown(tabTwo, { key: "ArrowRight" });
    expect(tabFour).toHaveFocus();
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Panel Four");

    fireEvent.keyDown(tabFour, { key: "Home" });
    expect(tabOne).toHaveFocus();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(<Tabs items={items} defaultValue="one" />);
    await expectNoA11yViolations(container);
  });
});
