import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AdminSandboxPoolsPage from "./page";

describe("AdminSandboxPoolsPage", () => {
  it("renders warm pools and adjusts target warm count", () => {
    render(<AdminSandboxPoolsPage />);
    expect(screen.getByText("Sandbox Warm Pools")).toBeInTheDocument();
    expect(screen.getByText("12 / 12")).toBeInTheDocument();

    const plusButtons = screen.getAllByRole("button", { name: "+1" });
    fireEvent.click(plusButtons[0]!);
    expect(screen.getByText("12 / 13")).toBeInTheDocument();
  });
});
