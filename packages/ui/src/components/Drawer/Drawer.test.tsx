import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Drawer } from "./Drawer";

describe("Drawer", () => {
  it("renders dialog with focus trap and closes on Escape", () => {
    const onOpenChange = vi.fn();
    render(
      <Drawer open onOpenChange={onOpenChange} title="Details">
        <button type="button">Action</button>
      </Drawer>,
    );

    expect(screen.getByRole("dialog", { name: "Details" })).toBeInTheDocument();

    const closeBtn = screen.getByRole("button", { name: "Close drawer" });
    const actionBtn = screen.getByRole("button", { name: "Action" });

    actionBtn.focus();
    fireEvent.keyDown(actionBtn, { key: "Tab" });
    expect(document.activeElement).toBe(closeBtn);

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("closes on swipe gesture toward the drawer edge", () => {
    const onOpenChange = vi.fn();
    render(
      <Drawer open side="right" onOpenChange={onOpenChange} title="Swipe Drawer">
        <p>Body</p>
      </Drawer>,
    );

    const dialog = screen.getByRole("dialog", { name: "Swipe Drawer" });
    fireEvent.touchStart(dialog, { touches: [{ clientX: 100, clientY: 200 }] });
    fireEvent.touchEnd(dialog, { changedTouches: [{ clientX: 200, clientY: 200 }] });

    expect(onOpenChange).toHaveBeenCalledWith(false);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Drawer open title="Accessible drawer" description="Drawer summary">
        <button type="button">Confirm</button>
      </Drawer>,
    );
    await expectNoA11yViolations(container);
  });
});
