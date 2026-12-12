import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AdminRedteamPage from "./page";

describe("AdminRedteamPage", () => {
  it("renders redteam probes and updates defense results when suite is run", () => {
    render(<AdminRedteamPage />);
    expect(screen.getByText("Red Team & Security Probes")).toBeInTheDocument();
    expect(screen.getByText("bypassed")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Run Red Team Suite" }));
    expect(screen.queryByText("bypassed")).not.toBeInTheDocument();
  });
});
