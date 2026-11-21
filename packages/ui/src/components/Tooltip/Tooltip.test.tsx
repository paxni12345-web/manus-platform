import "@testing-library/jest-dom/vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Tooltip } from "./Tooltip";

describe("Tooltip", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("shows on hover after delay and hides on mouse leave", () => {
    vi.useFakeTimers();
    render(
      <Tooltip content="Helpful tip" delay={150}>
        <button type="button">Trigger</button>
      </Tooltip>,
    );

    const btn = screen.getByRole("button", { name: "Trigger" });
    fireEvent.mouseEnter(btn);
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(150);
    });
    expect(screen.getByRole("tooltip")).toHaveTextContent("Helpful tip");

    fireEvent.mouseLeave(btn);
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();
  });

  it("shows on keyboard focus and closes on Escape", () => {
    render(
      <Tooltip content="Focus tip" delay={0}>
        <button type="button">Focus Trigger</button>
      </Tooltip>,
    );

    const btn = screen.getByRole("button", { name: "Focus Trigger" });
    fireEvent.focus(btn);
    const tip = screen.getByRole("tooltip");
    expect(tip).toHaveTextContent("Focus tip");
    expect(btn).toHaveAttribute("aria-describedby", tip.id);

    fireEvent.keyDown(btn, { key: "Escape" });
    expect(screen.queryByRole("tooltip")).not.toBeInTheDocument();
  });

  it("has no accessibility violations", async () => {
    const { container } = render(
      <Tooltip content="Accessible tip" delay={0}>
        <button type="button">Info</button>
      </Tooltip>,
    );
    fireEvent.focus(screen.getByRole("button", { name: "Info" }));
    await expectNoA11yViolations(container);
  });
});
