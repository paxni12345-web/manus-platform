import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { FlagEditor } from "./FlagEditor";

describe("FlagEditor", () => {
  it("validates rollout percentage range 0-100 before saving", () => {
    const onSave = vi.fn();
    render(
      <FlagEditor
        flag={{
          key: "enable_sandbox_v2",
          description: "Enable v2 sandbox pool",
          enabled: true,
          rollout_percent: 25,
          rules: [],
          updated_at: "2026-11-25T00:00:00Z",
        }}
        onSave={onSave}
      />,
    );

    const input = screen.getByLabelText("Rollout %");
    fireEvent.change(input, { target: { value: "150" } });
    fireEvent.click(screen.getByRole("button", { name: "Save Flag" }));

    expect(screen.getByRole("alert")).toHaveTextContent(/between 0 and 100/i);
    expect(onSave).not.toHaveBeenCalled();

    fireEvent.change(input, { target: { value: "50" } });
    fireEvent.click(screen.getByRole("button", { name: "Save Flag" }));
    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ rollout_percent: 50 }));
  });
});
