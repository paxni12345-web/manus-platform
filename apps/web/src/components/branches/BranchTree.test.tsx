/**
 * Unit tests for BranchTree verifying branch rendering and selection callback.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BranchTree } from "./BranchTree";

describe("BranchTree", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders branch states/scores and calls onSelectBranch when clicked", () => {
    const onSelect = vi.fn();
    render(
      <BranchTree
        branches={[
          {
            branch_id: "br_1",
            label: "Approach A",
            state: "completed",
            score: 0.91,
          },
          {
            branch_id: "br_2",
            parent_id: "br_1",
            label: "Approach B",
            state: "failed",
            score: 0.12,
          },
        ]}
        selectedBranchId="br_1"
        onSelectBranch={onSelect}
      />,
    );

    expect(screen.getByText("Approach A")).toBeInTheDocument();
    expect(screen.getByText(/State: completed · Score: 91%/)).toBeInTheDocument();
    expect(screen.getByText(/State: failed · Score: 12%/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /^Select$/i }));
    expect(onSelect).toHaveBeenCalledWith("br_2");
  });
});
