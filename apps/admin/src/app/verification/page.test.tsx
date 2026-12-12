import "@testing-library/jest-dom/vitest";

import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AdminVerificationPage from "./page";

describe("AdminVerificationPage", () => {
  it("renders verification runs and allows status override", () => {
    render(<AdminVerificationPage />);
    expect(screen.getByText("Verification & Critic Runs")).toBeInTheDocument();
    expect(screen.getByText("needs_review")).toBeInTheDocument();

    const failButtons = screen.getAllByRole("button", { name: "Mark Failed" });
    fireEvent.click(failButtons[1]!);
    expect(screen.getByText("failed")).toBeInTheDocument();
  });
});
