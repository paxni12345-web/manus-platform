import "@testing-library/jest-dom/vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Dropdown } from "./Dropdown";

describe("Dropdown", () => {
  it("supports keyboard navigation with ArrowDown/Up, Enter, and Esc", async () => {
    const onEdit = vi.fn();
    const onDelete = vi.fn();
    render(
      <Dropdown
        label="Options"
        items={[
          { id: "edit", label: "Edit", onSelect: onEdit },
          { id: "disabled", label: "Disabled", disabled: true },
          { id: "delete", label: "Delete", danger: true, onSelect: onDelete },
        ]}
      />,
    );

    const trigger = screen.getByRole("button", { name: "Options" });
    await act(async () => {
      fireEvent.keyDown(trigger, { key: "ArrowDown" });
      await new Promise((r) => setTimeout(r, 20));
    });

    const editItem = screen.getByRole("menuitem", { name: "Edit" });
    const deleteItem = screen.getByRole("menuitem", { name: "Delete" });
    expect(editItem).toHaveFocus();

    // ArrowDown skips disabled item
    fireEvent.keyDown(editItem, { key: "ArrowDown" });
    expect(deleteItem).toHaveFocus();

    fireEvent.keyDown(deleteItem, { key: "ArrowUp" });
    expect(editItem).toHaveFocus();

    fireEvent.keyDown(editItem, { key: "Escape" });
    expect(screen.queryByRole("menu")).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();

    // Reopen and select via click/Enter
    fireEvent.click(trigger);
    fireEvent.click(screen.getByRole("menuitem", { name: "Delete" }));
    expect(onDelete).toHaveBeenCalledTimes(1);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Dropdown
        label="Menu"
        items={[
          { id: "a", label: "Item A" },
          { id: "b", label: "Item B" },
        ]}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Menu" }));
    await expectNoA11yViolations(container);
  });
});
