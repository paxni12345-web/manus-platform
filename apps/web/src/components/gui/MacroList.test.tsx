/**
 * Component tests for MacroList verifying deletion removes the macro and play passes variables.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { type GuiMacro, MacroList } from "@/components/gui/MacroList";

describe("MacroList", () => {
  afterEach(() => {
    cleanup();
  });

  it("deletes macro from list and passes bound variables on play", () => {
    const onPlay = vi.fn();
    function Harness() {
      const [items, setItems] = useState<GuiMacro[]>([
        { id: "m1", name: "Export CSV", variables: ["date"], stepCount: 4 },
        { id: "m2", name: "Reset Filter", variables: [], stepCount: 2 },
      ]);
      return (
        <MacroList
          macros={items}
          onPlay={onPlay}
          onDelete={(id) => setItems((prev) => prev.filter((m) => m.id !== id))}
        />
      );
    }

    render(<Harness />);

    fireEvent.change(screen.getByLabelText("Export CSV date"), {
      target: { value: "2026-11-26" },
    });
    const [firstPlay] = screen.getAllByRole("button", { name: "Play" });
    expect(firstPlay).toBeDefined();
    if (firstPlay) {
      fireEvent.click(firstPlay);
    }
    expect(onPlay).toHaveBeenCalledWith("m1", { date: "2026-11-26" });

    fireEvent.click(screen.getByRole("button", { name: "Delete Export CSV" }));
    expect(screen.queryByText("Export CSV")).not.toBeInTheDocument();
    expect(screen.getByText("Reset Filter")).toBeInTheDocument();
  });
});
