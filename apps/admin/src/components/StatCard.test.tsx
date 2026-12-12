import "@testing-library/jest-dom/vitest";

import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatCard } from "./StatCard";

describe("StatCard", () => {
  it("renders em-dash when value is null, undefined, or empty", () => {
    const { rerender } = render(<StatCard label="Running Tasks" value={null} />);
    expect(screen.getByText("—")).toBeInTheDocument();

    rerender(<StatCard label="Running Tasks" value={undefined} />);
    expect(screen.getByText("—")).toBeInTheDocument();

    rerender(<StatCard label="Running Tasks" value="" />);
    expect(screen.getByText("—")).toBeInTheDocument();
  });

  it("renders negative trend and zero value properly", () => {
    render(<StatCard label="Error Rate" value={0} trend={-12.5} variant="danger" />);
    expect(screen.getByText("0")).toBeInTheDocument();
    expect(screen.getByText("-12.5% vs prev")).toBeInTheDocument();
  });
});
