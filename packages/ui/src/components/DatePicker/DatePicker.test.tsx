import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { DatePicker } from "./DatePicker";

describe("DatePicker", () => {
  it("opens calendar popup and selects a date", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    const { container } = render(
      <DatePicker
        label="Appointment"
        defaultValue={new Date(2026, 4, 15)}
        onChange={onChange}
      />,
    );

    const input = screen.getByLabelText("Appointment");
    expect(input).toHaveValue("2026-05-15");

    await user.click(screen.getByRole("button", { name: "Open calendar" }));
    expect(screen.getByRole("dialog", { name: "Choose date" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "20 May 2026" }));
    expect(input).toHaveValue("2026-05-20");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(onChange).toHaveBeenCalledTimes(1);

    await expectNoA11yViolations(container);
  });

  it("shows error on invalid date format", async () => {
    const user = userEvent.setup();
    const { container } = render(<DatePicker label="Due date" />);

    const input = screen.getByLabelText("Due date");
    await user.type(input, "2026-02-30");

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Invalid date format. Use YYYY-MM-DD.",
    );
    expect(input).toHaveAttribute("aria-invalid", "true");

    await expectNoA11yViolations(container);
  });
});
