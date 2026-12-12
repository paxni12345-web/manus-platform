import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { BreakGlassDialog } from "./BreakGlassDialog";

describe("BreakGlassDialog", () => {
  it("blocks submission when audit reason is missing or too short", () => {
    const onSubmit = vi.fn();
    render(
      <BreakGlassDialog
        open={true}
        targetUserId="usr_123"
        onClose={() => {}}
        onSubmit={onSubmit}
      />,
    );

    const submitBtn = screen.getByRole("button", { name: "Grant Break-Glass Access" });
    expect(submitBtn).toBeDisabled();

    fireEvent.change(screen.getByLabelText(/Audit Reason/i), {
      target: { value: "short" },
    });
    expect(submitBtn).toBeDisabled();
    expect(onSubmit).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Audit Reason/i), {
      target: { value: "SEC-901 investigating abuse report" },
    });
    expect(submitBtn).not.toBeDisabled();

    fireEvent.click(submitBtn);
    expect(onSubmit).toHaveBeenCalledWith("usr_123", "SEC-901 investigating abuse report");
  });
});
