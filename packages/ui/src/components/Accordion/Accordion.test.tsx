import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Accordion } from "./Accordion";

const items = [
  { id: "a", title: "Section A", content: "Content A" },
  { id: "b", title: "Section B", content: "Content B" },
];

describe("Accordion", () => {
  it("toggles single item and updates aria-expanded", () => {
    render(<Accordion items={items} defaultValue={["a"]} />);
    const btnA = screen.getByRole("button", { name: "Section A" });
    const btnB = screen.getByRole("button", { name: "Section B" });

    expect(btnA).toHaveAttribute("aria-expanded", "true");
    expect(btnB).toHaveAttribute("aria-expanded", "false");

    fireEvent.click(btnB);
    expect(btnA).toHaveAttribute("aria-expanded", "false");
    expect(btnB).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(btnB);
    expect(btnB).toHaveAttribute("aria-expanded", "false");
  });

  it("supports multiple open items", () => {
    render(<Accordion type="multiple" items={items} />);
    const btnA = screen.getByRole("button", { name: "Section A" });
    const btnB = screen.getByRole("button", { name: "Section B" });

    fireEvent.click(btnA);
    fireEvent.click(btnB);
    expect(btnA).toHaveAttribute("aria-expanded", "true");
    expect(btnB).toHaveAttribute("aria-expanded", "true");
  });

  it("has no accessibility violations", async () => {
    const { container } = render(<Accordion items={items} defaultValue={["a"]} />);
    await expectNoA11yViolations(container);
  });
});
