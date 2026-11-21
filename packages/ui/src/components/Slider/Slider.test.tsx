import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Slider } from "./Slider";

describe("Slider", () => {
  it("adjusts single-thumb value with arrow keys", () => {
    const onChange = vi.fn();
    render(<Slider label="Opacity" defaultValue={50} step={5} onChange={onChange} />);

    const slider = screen.getByRole("slider", { name: "Opacity" });
    fireEvent.keyDown(slider, { key: "ArrowRight" });
    expect(slider).toHaveAttribute("aria-valuenow", "55");
    expect(onChange).toHaveBeenLastCalledWith(55);

    fireEvent.keyDown(slider, { key: "ArrowLeft" });
    expect(slider).toHaveAttribute("aria-valuenow", "50");
  });

  it("supports two-thumb range slider and prevents crossing", () => {
    const onChange = vi.fn();
    render(<Slider label="Range" defaultValue={[20, 30]} step={10} onChange={onChange} />);

    const sliders = screen.getAllByRole("slider");
    expect(sliders).toHaveLength(2);

    fireEvent.keyDown(sliders[0]!, { key: "ArrowRight" });
    expect(sliders[0]).toHaveAttribute("aria-valuenow", "30");

    // Cannot exceed upper thumb
    fireEvent.keyDown(sliders[0]!, { key: "ArrowRight" });
    expect(sliders[0]).toHaveAttribute("aria-valuenow", "30");

    fireEvent.keyDown(sliders[1]!, { key: "ArrowUp" });
    expect(sliders[1]).toHaveAttribute("aria-valuenow", "40");
    expect(onChange).toHaveBeenLastCalledWith([30, 40]);
  });

  it("has no accessibility violations", async () => {
    const { container } = render(<Slider label="ช่วงราคา" defaultValue={[20, 80]} />);
    await expectNoA11yViolations(container);
  });
});
