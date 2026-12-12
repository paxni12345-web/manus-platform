import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AdminChannelsPage from "./page";

describe("AdminChannelsPage", () => {
  it("renders channel bridges and allows filtering and toggling", () => {
    render(<AdminChannelsPage />);
    expect(screen.getByText("Messaging Channels")).toBeInTheDocument();
    expect(screen.getByText("TH-Ops")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "line" }));
    expect(screen.getByText("TH-Ops")).toBeInTheDocument();
    expect(screen.queryByText("Core-Eng")).not.toBeInTheDocument();

    const toggle = screen.getByRole("switch", { name: "Toggle ch_line_1" });
    fireEvent.click(toggle);
    expect(screen.getByText("paused")).toBeInTheDocument();
  });
});
