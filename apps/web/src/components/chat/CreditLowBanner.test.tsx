/**
 * Unit tests for CreditLowBanner verifying threshold display and dismissal.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CreditLowBanner } from "./CreditLowBanner";

describe("CreditLowBanner", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders when credits are low and can be dismissed", () => {
    const onDismiss = vi.fn();
    render(
      <CreditLowBanner
        remainingCredits={25}
        threshold={100}
        onDismiss={onDismiss}
      />,
    );

    expect(screen.getByRole("alert")).toHaveTextContent(/25 credits remaining/);
    fireEvent.click(screen.getByRole("button", { name: /Dismiss low credit warning/i }));

    expect(onDismiss).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("does not render when remaining credits exceed threshold", () => {
    render(<CreditLowBanner remainingCredits={500} threshold={100} />);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
