/**
 * Unit tests for EmptyState verifying starter example selection prefill callbacks.
 *
 * Purpose: Confirm empty task state displays starter prompts in Thai/English and emits selected prompt.
 * Constraints: Zero `any`, explicit cleanup, < 65 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { EmptyState } from "./EmptyState";

describe("EmptyState", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders Thai empty state by default and prefills prompt on example click", () => {
    const onSelectExample = vi.fn();
    render(<EmptyState onSelectExample={onSelectExample} />);

    expect(screen.getByText("ยังไม่มีประวัติงาน")).toBeInTheDocument();
    const researchExample = "สรุปข่าว AI ล่าสุด 5 ข่าว พร้อมลิงก์อ้างอิงเป็น Markdown";
    fireEvent.click(screen.getByRole("button", { name: researchExample }));
    expect(onSelectExample).toHaveBeenCalledWith(researchExample);
  });

  it("supports English localization and custom title/hint overrides", () => {
    const onSelectExample = vi.fn();
    render(
      <EmptyState
        locale="en"
        title="Nothing queued"
        hint="Pick a template below"
        onSelectExample={onSelectExample}
      />,
    );

    expect(screen.getByText("Nothing queued")).toBeInTheDocument();
    expect(screen.getByText("Pick a template below")).toBeInTheDocument();
    const webExample = "Build a mobile-responsive landing page and preview it live";
    fireEvent.click(screen.getByRole("button", { name: webExample }));
    expect(onSelectExample).toHaveBeenCalledWith(webExample);
  });
});
