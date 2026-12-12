import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { KillSwitchPanel } from "./KillSwitchPanel";

describe("KillSwitchPanel", () => {
  it("requires 2-step confirmation (reason + exact phrase) before invoking kill switch", async () => {
    const onToggleKillSwitch = vi.fn();
    const onToggleMaintenance = vi.fn();

    render(
      <KillSwitchPanel
        killSwitchEnabled={false}
        maintenanceEnabled={false}
        onToggleKillSwitch={onToggleKillSwitch}
        onToggleMaintenance={onToggleMaintenance}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Activate Kill Switch" }));
    expect(onToggleKillSwitch).not.toHaveBeenCalled();

    const confirmBtn = screen.getByRole("button", { name: "Confirm Action" });
    expect(confirmBtn).toBeDisabled();

    fireEvent.change(screen.getByLabelText(/Audit Reason/i), {
      target: { value: "INC-402 runaway loop" },
    });
    expect(confirmBtn).toBeDisabled();

    fireEvent.change(screen.getByPlaceholderText("ENABLE KILL SWITCH"), {
      target: { value: "ENABLE KILL SWITCH" },
    });
    expect(confirmBtn).not.toBeDisabled();

    fireEvent.click(confirmBtn);
    expect(onToggleKillSwitch).toHaveBeenCalledWith(true, "INC-402 runaway loop");
  });
});
