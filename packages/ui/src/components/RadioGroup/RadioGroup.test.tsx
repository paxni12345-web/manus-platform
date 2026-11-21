import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { RadioGroup } from "./RadioGroup";

const OPTIONS = [
  { value: "one", label: "Option One" },
  { value: "two", label: "Option Two", disabled: true },
  { value: "three", label: "Option Three" },
];

describe("RadioGroup", () => {
  it("selects option on click and supports arrow key navigation skipping disabled items", () => {
    const onValueChange = vi.fn();
    render(
      <RadioGroup
        label="Choices"
        defaultValue="one"
        onValueChange={onValueChange}
        options={OPTIONS}
      />,
    );

    const first = screen.getByRole("radio", { name: "Option One" });
    const third = screen.getByRole("radio", { name: "Option Three" });

    expect(first).toHaveAttribute("aria-checked", "true");
    first.focus();
    fireEvent.keyDown(first, { key: "ArrowDown" });

    expect(onValueChange).toHaveBeenCalledWith("three");
    expect(third).toHaveAttribute("aria-checked", "true");
    expect(document.activeElement).toBe(third);

    fireEvent.keyDown(third, { key: "ArrowUp" });
    expect(onValueChange).toHaveBeenCalledWith("one");
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <RadioGroup label="Accessible choices" defaultValue="one" options={OPTIONS} />,
    );
    await expectNoA11yViolations(container);
  });
});
