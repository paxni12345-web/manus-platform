/**
 * Unit tests for CriteriaEditor verifying user-added criteria are locked and propagated.
 *
 * Purpose: Ensure user-added/edited criteria are included in saved output with edited_by="user".
 * Constraints: Zero `any`, isolated cleanup, <= 120 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import React, { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CriteriaEditor, type CriteriaItem } from "./CriteriaEditor";

function Harness({
  initial,
  onSave,
}: {
  initial: CriteriaItem[];
  onSave: (items: CriteriaItem[]) => void;
}): React.ReactElement {
  const [items, setItems] = useState<CriteriaItem[]>(initial);
  return <CriteriaEditor items={items} onChange={setItems} onSave={onSave} />;
}

describe("CriteriaEditor", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("propagates user-added criteria as locked user items on save", () => {
    const onSave = vi.fn();
    const initial: CriteriaItem[] = [
      {
        id: "c1",
        text: "Output file exists",
        checker: "file_exists",
        required: true,
        edited_by: "agent",
        locked: false,
      },
    ];

    render(<Harness initial={initial} onSave={onSave} />);

    fireEvent.change(screen.getByLabelText("New criterion text"), {
      target: { value: "Includes executive summary" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add criterion" }));
    fireEvent.click(screen.getByRole("button", { name: "Save criteria" }));

    expect(onSave).toHaveBeenCalledTimes(1);
    const saved = onSave.mock.calls[0]?.[0] as CriteriaItem[];
    expect(saved).toHaveLength(2);
    expect(saved[1]).toMatchObject({
      text: "Includes executive summary",
      edited_by: "user",
      locked: true,
    });
  });

  it("allows editing and removing criteria", () => {
    const onSave = vi.fn();
    const initial: CriteriaItem[] = [
      {
        id: "c1",
        text: "Draft exists",
        checker: "file_exists",
        required: true,
        edited_by: "agent",
        locked: false,
      },
    ];

    render(<Harness initial={initial} onSave={onSave} />);

    fireEvent.change(screen.getByLabelText("Criterion 1 text"), {
      target: { value: "Final report exists" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save criteria" }));

    const saved = onSave.mock.calls[0]?.[0] as CriteriaItem[];
    expect(saved[0]?.text).toBe("Final report exists");
    expect(saved[0]?.edited_by).toBe("user");
    expect(saved[0]?.locked).toBe(true);

    fireEvent.click(screen.getByRole("button", { name: "Remove criterion Final report exists" }));
    fireEvent.click(screen.getByRole("button", { name: "Save criteria" }));
    expect(onSave.mock.calls[1]?.[0]).toEqual([]);
  });
});
