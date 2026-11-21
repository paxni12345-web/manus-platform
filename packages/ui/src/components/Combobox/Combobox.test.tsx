import "@testing-library/jest-dom/vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoA11yViolations } from "../../test/axe";
import { Combobox } from "./Combobox";

describe("Combobox", () => {
  it("loads async options and selects with keyboard", async () => {
    const user = userEvent.setup();
    const loadOptions = vi.fn(async (query: string) => [
      { value: "bkk", label: `Bangkok (${query || "all"})` },
      { value: "cnx", label: "Chiang Mai" },
    ]);
    const onChange = vi.fn();

    const { container } = render(
      <Combobox label="City" loadOptions={loadOptions} onChange={onChange} />,
    );

    const input = screen.getByRole("combobox", { name: "City" });
    await user.click(input);
    await user.type(input, "b");

    await waitFor(() => {
      expect(screen.getByRole("option", { name: "Bangkok (b)" })).toBeInTheDocument();
    });

    await user.keyboard("{ArrowDown}{Enter}");
    expect(onChange).toHaveBeenCalledWith("cnx", { value: "cnx", label: "Chiang Mai" });
    expect(input).toHaveValue("Chiang Mai");

    await expectNoA11yViolations(container);
  });

  it("does not select mid-word during Thai IME composition", () => {
    const onChange = vi.fn();
    render(
      <Combobox
        label="จังหวัด"
        options={[
          { value: "bkk", label: "กรุงเทพมหานคร" },
          { value: "cnx", label: "เชียงใหม่" },
        ]}
        onChange={onChange}
      />,
    );

    const input = screen.getByRole("combobox", { name: "จังหวัด" });
    fireEvent.focus(input);
    fireEvent.compositionStart(input);
    fireEvent.change(input, { target: { value: "กร" } });
    fireEvent.keyDown(input, { key: "Enter", isComposing: true });

    expect(onChange).not.toHaveBeenCalled();

    fireEvent.compositionEnd(input, { target: { value: "กรุงเทพ" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(onChange).toHaveBeenCalledWith("bkk", {
      value: "bkk",
      label: "กรุงเทพมหานคร",
    });
  });
});
