/**
 * Unit tests for ThemeToggle verifying light/dark/system switching, `.dark` root class, and persistence.
 *
 * Purpose: Ensure theme toggling updates ui-store, localStorage, and responds to prefers-color-scheme changes.
 * Constraints: Zero `any`, isolated jsdom cleanup, < 150 LOC.
 */

import "@testing-library/jest-dom/vitest";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useUiStore } from "@/stores/ui-store";

import { THEME_STORAGE_KEY, ThemeToggle } from "./ThemeToggle";

interface MockMediaQueryList {
  matches: boolean;
  media: string;
  addEventListener: (_type: string, listener: () => void) => void;
  removeEventListener: (_type: string, listener: () => void) => void;
  trigger: (nextMatches: boolean) => void;
}

function installMatchMediaMock(initialMatches: boolean): MockMediaQueryList {
  let listener: (() => void) | null = null;
  const mql: MockMediaQueryList = {
    matches: initialMatches,
    media: "(prefers-color-scheme: dark)",
    addEventListener: (_type, cb) => {
      listener = cb;
    },
    removeEventListener: (_type, cb) => {
      if (listener === cb) listener = null;
    },
    trigger: (nextMatches: boolean) => {
      mql.matches = nextMatches;
      listener?.();
    },
  };
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: vi.fn().mockReturnValue(mql),
  });
  return mql;
}

describe("ThemeToggle", () => {
  beforeEach(() => {
    useUiStore.getState().resetUi();
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
    delete document.documentElement.dataset.theme;
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("renders light, dark, and system buttons and switches root .dark class + localStorage", () => {
    installMatchMediaMock(false);
    render(<ThemeToggle locale="en" />);

    const lightBtn = screen.getByRole("button", { name: "Light" });
    const darkBtn = screen.getByRole("button", { name: "Dark" });
    const systemBtn = screen.getByRole("button", { name: "System" });

    fireEvent.click(lightBtn);
    expect(lightBtn).toHaveAttribute("aria-pressed", "true");
    expect(document.documentElement).not.toHaveClass("dark");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("light");
    expect(useUiStore.getState().theme).toBe("light");

    fireEvent.click(darkBtn);
    expect(darkBtn).toHaveAttribute("aria-pressed", "true");
    expect(document.documentElement).toHaveClass("dark");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("dark");
    expect(useUiStore.getState().theme).toBe("dark");

    fireEvent.click(systemBtn);
    expect(systemBtn).toHaveAttribute("aria-pressed", "true");
    expect(document.documentElement).not.toHaveClass("dark");
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe("system");
  });

  it("tracks system prefers-color-scheme changes live while in system mode", () => {
    const mql = installMatchMediaMock(false);
    render(<ThemeToggle locale="en" />);

    fireEvent.click(screen.getByRole("button", { name: "System" }));
    expect(document.documentElement).not.toHaveClass("dark");

    act(() => {
      mql.trigger(true);
    });
    expect(document.documentElement).toHaveClass("dark");

    act(() => {
      mql.trigger(false);
    });
    expect(document.documentElement).not.toHaveClass("dark");
  });

  it("restores previously persisted theme preference from localStorage on mount", () => {
    installMatchMediaMock(false);
    window.localStorage.setItem(THEME_STORAGE_KEY, "light");
    render(<ThemeToggle locale="th" />);

    expect(useUiStore.getState().theme).toBe("light");
    expect(document.documentElement).not.toHaveClass("dark");
    expect(screen.getByRole("button", { name: "สว่าง" })).toHaveAttribute("aria-pressed", "true");
  });
});
