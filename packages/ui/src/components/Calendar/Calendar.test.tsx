import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Calendar } from "./Calendar";

describe("Calendar", () => {
  it("renders CE year in English locale and selects a date", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const { container } = render(
      <Calendar locale="en" defaultValue={new Date(2026, 4, 15)} onChange={onChange} />,
    );

    expect(screen.getByText("May 2026")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "20 May 2026" }));
    expect(onChange).toHaveBeenCalledTimes(1);
    const selected = onChange.mock.calls[0]?.[0] as Date;
    expect(selected.getFullYear()).toBe(2026);
    expect(selected.getMonth()).toBe(4);
    expect(selected.getDate()).toBe(20);

    await expectNoA11yViolations(container);
  });

  it("renders Buddhist Era (พ.ศ., +543) in Thai locale", async () => {
    const { container } = render(
      <Calendar locale="th" defaultValue={new Date(2026, 4, 15)} />,
    );

    // 2026 + 543 = 2569
    expect(screen.getByText("พฤษภาคม พ.ศ. 2569")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "15 พฤษภาคม พ.ศ. 2569" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );

    await expectNoA11yViolations(container);
  });
});
