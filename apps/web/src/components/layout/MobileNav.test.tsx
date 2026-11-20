/**
 * Unit tests for MobileNav verifying tab switching and WAI-ARIA `role="tablist"` keyboard navigation.
 *
 * Purpose: Confirm mobile workspace tabs (Chat/Computer/Plan) follow accessible tablist semantics.
 * Constraints: Zero `any`, explicit cleanup, < 120 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { MobileNav } from "./MobileNav";

describe("MobileNav", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders accessible WAI-ARIA tablist in Thai by default and switches tabs on click", () => {
    const onTabChange = vi.fn();
    render(<MobileNav onTabChange={onTabChange} />);

    const tablist = screen.getByRole("tablist");
    expect(tablist).toHaveAttribute("aria-orientation", "horizontal");

    const tabs = screen.getAllByRole("tab");
    expect(tabs).toHaveLength(3);
    expect(tabs[0]).toHaveTextContent("แชท");
    expect(tabs[1]).toHaveTextContent("คอมพิวเตอร์");
    expect(tabs[2]).toHaveTextContent("แผนงาน");
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
    expect(tabs[0]).toHaveAttribute("tabindex", "0");
    expect(tabs[1]).toHaveAttribute("aria-selected", "false");
    expect(tabs[1]).toHaveAttribute("tabindex", "-1");

    fireEvent.click(tabs[1]!);
    expect(onTabChange).toHaveBeenCalledWith("computer");
    expect(tabs[1]).toHaveAttribute("aria-selected", "true");
    expect(tabs[0]).toHaveAttribute("aria-selected", "false");
  });

  it("supports ArrowRight, ArrowLeft, Home, and End keyboard navigation across tabs", () => {
    const onTabChange = vi.fn();
    render(<MobileNav locale="en" defaultTab="chat" onTabChange={onTabChange} />);

    const chatTab = screen.getByRole("tab", { name: "Chat" });
    const computerTab = screen.getByRole("tab", { name: "Computer" });
    const planTab = screen.getByRole("tab", { name: "Plan" });

    chatTab.focus();
    fireEvent.keyDown(chatTab, { key: "ArrowRight" });
    expect(onTabChange).toHaveBeenLastCalledWith("computer");
    expect(document.activeElement).toBe(computerTab);

    fireEvent.keyDown(computerTab, { key: "End" });
    expect(onTabChange).toHaveBeenLastCalledWith("plan");
    expect(document.activeElement).toBe(planTab);

    fireEvent.keyDown(planTab, { key: "ArrowRight" });
    expect(onTabChange).toHaveBeenLastCalledWith("chat");
    expect(document.activeElement).toBe(chatTab);

    fireEvent.keyDown(chatTab, { key: "ArrowLeft" });
    expect(onTabChange).toHaveBeenLastCalledWith("plan");
    expect(document.activeElement).toBe(planTab);

    fireEvent.keyDown(planTab, { key: "Home" });
    expect(onTabChange).toHaveBeenLastCalledWith("chat");
    expect(document.activeElement).toBe(chatTab);
  });
});
