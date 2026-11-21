/**
 * Unit tests for MemoryItemRow verifying content display and edit/delete callbacks.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { MemoryItem } from "@/hooks/use-memory";

import { MemoryItemRow } from "./MemoryItemRow";

const SAMPLE_ITEM: MemoryItem = {
  id: "mem-1",
  content: "Prefers TypeScript strict mode",
  category: "preferences",
  source_task_id: "task-42",
  created_at: "2026-11-10T10:00:00Z",
  updated_at: "2026-11-11T10:00:00Z",
};

describe("MemoryItemRow", () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders memory content, category, and triggers edit and delete callbacks", () => {
    const onEdit = vi.fn();
    const onDelete = vi.fn();

    render(
      <MemoryItemRow item={SAMPLE_ITEM} onEdit={onEdit} onDelete={onDelete} locale="en" />,
    );

    expect(screen.getByText("Prefers TypeScript strict mode")).toBeInTheDocument();
    expect(screen.getByText("preferences")).toBeInTheDocument();
    expect(screen.getByText(/task-42/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Edit memory" }));
    expect(onEdit).toHaveBeenCalledWith(SAMPLE_ITEM);

    fireEvent.click(screen.getByRole("button", { name: "Delete memory" }));
    expect(onDelete).toHaveBeenCalledWith(SAMPLE_ITEM);
  });
});
