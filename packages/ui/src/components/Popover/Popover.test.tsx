import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { clampPopoverPosition, Popover } from "./Popover";

describe("Popover", () => {
  it("toggles on trigger click and closes on Escape", () => {
    render(
      <Popover trigger={<button type="button">Info</button>}>
        <p>Popover body</p>
      </Popover>,
    );

    const trigger = screen.getByRole("button", { name: "Info" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

    fireEvent.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("dialog")).toHaveTextContent("Popover body");

    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("clamps and flips position at viewport boundaries", () => {
    const pos = clampPopoverPosition(
      { top: 750, bottom: 780, left: 950, right: 1010, width: 60, height: 30 },
      { width: 200, height: 120 },
      { width: 1024, height: 800 },
      "bottom",
      8,
      8,
    );

    expect(pos.placement).toBe("top");
    expect(pos.left).toBeLessThanOrEqual(1024 - 200 - 8);
    expect(pos.top).toBeGreaterThanOrEqual(8);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Popover defaultOpen trigger={<button type="button">Open</button>}>
        <p>Accessible content</p>
      </Popover>,
    );
    await expectNoA11yViolations(container);
  });
});
