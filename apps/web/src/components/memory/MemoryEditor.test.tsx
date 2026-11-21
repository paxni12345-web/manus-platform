/**
 * Unit tests for MemoryEditor verifying validation, create mode, and edit mode.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { MemoryEditor } from "./MemoryEditor";

describe("MemoryEditor", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("validates empty content and submits valid memory", async () => {
    const onSave = vi.fn().mockResolvedValue(undefined);
    const onOpenChange = vi.fn();

    render(
      <MemoryEditor open={true} onOpenChange={onOpenChange} onSave={onSave} locale="en" />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Memory content is required.");
    expect(onSave).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Content"), { target: { value: "Uses pnpm" } });
    fireEvent.change(screen.getByLabelText("Category (optional)"), { target: { value: "tooling" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(onSave).toHaveBeenCalledWith({ content: "Uses pnpm", category: "tooling" });
      expect(onOpenChange).toHaveBeenCalledWith(false);
    });
  });

  it("pre-populates fields in edit mode", () => {
    render(
      <MemoryEditor
        open={true}
        onOpenChange={vi.fn()}
        onSave={vi.fn()}
        initialItem={{
          id: "m1",
          content: "Existing memory",
          category: "work",
          created_at: "2026-11-10T00:00:00Z",
          updated_at: "2026-11-10T00:00:00Z",
        }}
        locale="en"
      />,
    );

    expect(screen.getByLabelText("Content")).toHaveValue("Existing memory");
    expect(screen.getByLabelText("Category (optional)")).toHaveValue("work");
  });
});
