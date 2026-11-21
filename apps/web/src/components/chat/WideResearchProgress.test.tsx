/**
 * Tests for WideResearchProgress verifying live done/failed/total counts and progressbar.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { WideResearchProgress } from "@/components/chat/WideResearchProgress";

describe("WideResearchProgress", () => {
  afterEach(() => {
    cleanup();
  });

  it("renders live done, failed, and total counts and updates on rerender", () => {
    const onCancel = vi.fn();
    const { rerender } = render(
      <WideResearchProgress
        done={3}
        failed={1}
        total={10}
        onCancel={onCancel}
        branches={[
          { id: "b1", label: "Source A", status: "done" },
          { id: "b2", label: "Source B", status: "failed" },
        ]}
      />,
    );

    expect(screen.getByText("3 done")).toBeInTheDocument();
    expect(screen.getByText("1 failed")).toBeInTheDocument();
    expect(screen.getByText("/ 10 total")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "40");

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledTimes(1);

    rerender(<WideResearchProgress done={9} failed={1} total={10} onCancel={onCancel} />);
    expect(screen.getByText("9 done")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "100");
    expect(screen.queryByRole("button", { name: "Cancel" })).not.toBeInTheDocument();
  });
});
