/**
 * Tests for MemoryRecallChip verifying toggling of the recalled memory list.
 */

import "@testing-library/jest-dom/vitest";

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { MemoryRecallChip, type RecalledMemory } from "@/components/chat/MemoryRecallChip";

const MEMORIES: readonly RecalledMemory[] = [
  { id: "m1", content: "User prefers TypeScript strict mode", category: "preference", score: 0.92 },
  { id: "m2", content: "Deploy target is Singapore region", category: "fact", score: 0.85 },
];

describe("MemoryRecallChip", () => {
  afterEach(() => {
    cleanup();
  });

  it("toggles the recalled memory list on click", () => {
    const onSelectMemory = vi.fn();
    render(<MemoryRecallChip memories={MEMORIES} onSelectMemory={onSelectMemory} />);

    const toggle = screen.getByRole("button", { name: /Recalled 2 memories/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("list", { name: "Recalled memories" })).not.toBeInTheDocument();

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("list", { name: "Recalled memories" })).toBeInTheDocument();
    expect(screen.getByText("User prefers TypeScript strict mode")).toBeInTheDocument();

    fireEvent.click(screen.getByText("User prefers TypeScript strict mode"));
    expect(onSelectMemory).toHaveBeenCalledWith(MEMORIES[0]);

    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("list", { name: "Recalled memories" })).not.toBeInTheDocument();
  });

  it("renders nothing when memories list is empty", () => {
    const { container } = render(<MemoryRecallChip memories={[]} />);
    expect(container.firstChild).toBeNull();
  });
});
