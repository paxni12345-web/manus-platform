import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Chip } from "./Chip";

describe("Chip", () => {
  it("toggles selection state when selectable", async () => {
    const user = userEvent.setup();
    const onSelectedChange = vi.fn();
    const { container } = render(
      <Chip selectable onSelectedChange={onSelectedChange}>
        React
      </Chip>,
    );

    const button = screen.getByRole("button", { name: "React" });
    expect(button).toHaveAttribute("aria-pressed", "false");

    await user.click(button);
    expect(button).toHaveAttribute("aria-pressed", "true");
    expect(onSelectedChange).toHaveBeenCalledWith(true);

    await expectNoA11yViolations(container);
  });

  it("removes on remove button click and Backspace/Delete key", async () => {
    const user = userEvent.setup();
    const onRemove = vi.fn();
    const { container } = render(
      <Chip removable onRemove={onRemove} removeLabel="Remove tag">
        Filter
      </Chip>,
    );

    const removeBtn = screen.getByRole("button", { name: "Remove tag" });
    await user.click(removeBtn);
    expect(onRemove).toHaveBeenCalledTimes(1);

    removeBtn.focus();
    await user.keyboard("{Backspace}");
    expect(onRemove).toHaveBeenCalledTimes(2);

    await user.keyboard("{Delete}");
    expect(onRemove).toHaveBeenCalledTimes(3);

    await expectNoA11yViolations(container);
  });
});
