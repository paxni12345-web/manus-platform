import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Select } from "./Select";

const options = [
  { value: "alpha", label: "Alpha" },
  { value: "beta", label: "Beta" },
  { value: "gamma", label: "Gamma", disabled: true },
  { value: "delta", label: "Delta" },
];

describe("Select", () => {
  it("opens listbox and navigates with keyboard", () => {
    const onChange = vi.fn();
    render(<Select label="Greek" options={options} onChange={onChange} />);

    const trigger = screen.getByRole("combobox", { name: "Greek" });
    fireEvent.keyDown(trigger, { key: "ArrowDown" });
    expect(screen.getByRole("listbox")).toBeInTheDocument();

    fireEvent.keyDown(trigger, { key: "ArrowDown" }); // Beta
    fireEvent.keyDown(trigger, { key: "ArrowDown" }); // skips disabled Gamma -> Delta
    fireEvent.keyDown(trigger, { key: "Enter" });

    expect(onChange).toHaveBeenCalledWith("delta");
    expect(trigger).toHaveTextContent("Delta");
  });

  it("supports typeahead selection", () => {
    const onChange = vi.fn();
    render(<Select label="Greek" options={options} onChange={onChange} />);

    const trigger = screen.getByRole("combobox", { name: "Greek" });
    fireEvent.keyDown(trigger, { key: "b" });
    expect(onChange).toHaveBeenCalledWith("beta");
    expect(trigger).toHaveTextContent("Beta");
  });

  it("has no accessibility violations", async () => {
    const { container } = render(<Select label="เลือก" options={options} defaultValue="alpha" />);
    await expectNoA11yViolations(container);
  });
});
