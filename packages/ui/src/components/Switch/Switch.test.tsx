import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Switch } from "./Switch";

describe("Switch", () => {
  it("toggles aria-checked and calls onChange", () => {
    const onChange = vi.fn();
    render(<Switch label="Auto-save" onChange={onChange} />);

    const toggle = screen.getByRole("switch", { name: "Auto-save" });
    expect(toggle).toHaveAttribute("aria-checked", "false");

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-checked", "true");
    expect(onChange).toHaveBeenCalledWith(true);

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-checked", "false");
    expect(onChange).toHaveBeenCalledWith(false);
  });

  it("does not toggle when disabled", () => {
    const onChange = vi.fn();
    render(<Switch label="Locked" disabled onChange={onChange} />);

    const toggle = screen.getByRole("switch", { name: "Locked" });
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-checked", "false");
    expect(onChange).not.toHaveBeenCalled();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Switch label="การแจ้งเตือน" description="รับการแจ้งเตือนผ่านระบบ" defaultChecked />,
    );
    await expectNoA11yViolations(container);
  });
});
