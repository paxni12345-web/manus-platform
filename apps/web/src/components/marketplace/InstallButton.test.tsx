import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InstallButton } from "./InstallButton";

afterEach(cleanup);

describe("InstallButton", () => {
  it("does not install unless permissions are explicitly confirmed", () => {
    const onInstall = vi.fn();
    render(
      <InstallButton
        listingId="lst-1"
        permissions={["files:read"]}
        onInstall={onInstall}
      />,
    );

    const btn = screen.getByRole("button", { name: "Confirm & Install" });
    expect(btn).toBeDisabled();
    fireEvent.click(btn);
    expect(onInstall).not.toHaveBeenCalled();

    fireEvent.click(
      screen.getByRole("checkbox", {
        name: /I have reviewed these permissions and confirm installation/i,
      }),
    );
    expect(btn).toBeEnabled();
    fireEvent.click(btn);
    expect(onInstall).toHaveBeenCalledWith("lst-1");
  });
});
