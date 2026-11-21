import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Dialog } from "./Dialog";

describe("Dialog", () => {
  it("locks body scroll when open and closes on Escape and backdrop click", () => {
    const onClose = vi.fn();
    const { rerender } = render(
      <Dialog open onClose={onClose} title="Settings" description="Edit preferences">
        <button type="button">Save</button>
      </Dialog>,
    );

    expect(screen.getByRole("dialog", { name: "Settings" })).toBeInTheDocument();
    expect(document.body.style.overflow).toBe("hidden");

    fireEvent.keyDown(document, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId("dialog-backdrop"));
    expect(onClose).toHaveBeenCalledTimes(2);

    rerender(
      <Dialog open={false} onClose={onClose} title="Settings">
        <button type="button">Save</button>
      </Dialog>,
    );
    expect(document.body.style.overflow).toBe("");
  });

  it("traps focus inside dialog on Tab", () => {
    render(
      <Dialog open onClose={() => {}} title="Trap">
        <button type="button">Action</button>
      </Dialog>,
    );
    const dialog = screen.getByRole("dialog");
    const closeBtn = screen.getByRole("button", { name: "Close dialog" });
    const actionBtn = screen.getByRole("button", { name: "Action" });

    expect(closeBtn).toHaveFocus();
    actionBtn.focus();
    fireEvent.keyDown(dialog, { key: "Tab" });
    expect(closeBtn).toHaveFocus();

    fireEvent.keyDown(dialog, { key: "Tab", shiftKey: true });
    expect(actionBtn).toHaveFocus();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Dialog open onClose={() => {}} title="Accessible Dialog" description="Details">
        <button type="button">Confirm</button>
      </Dialog>,
    );
    await expectNoA11yViolations(container);
  });
});
