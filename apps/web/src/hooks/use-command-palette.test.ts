/**
 * Unit tests for useCommandPalette hook.
 *
 * Purpose: Verify command registration, query filtering across label/group/keywords, and execution.
 */

import { act, renderHook } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { useCommandStore } from "@/stores/command-store";

import { useCommandPalette } from "./use-command-palette";

describe("useCommandPalette", () => {
  beforeEach(() => {
    useCommandStore.getState().reset();
  });

  it("toggles open state and resets query on close", () => {
    const { result } = renderHook(() => useCommandPalette());

    expect(result.current.open).toBe(false);
    act(() => {
      result.current.setOpen(true);
      result.current.setQuery("new");
    });
    expect(result.current.open).toBe(true);
    expect(result.current.query).toBe("new");

    act(() => {
      result.current.toggle();
    });
    expect(result.current.open).toBe(false);
    expect(result.current.query).toBe("");
  });

  it("registers actions and filters by label, group, and keywords", () => {
    const { result } = renderHook(() => useCommandPalette());
    const runTask = vi.fn();
    const runSettings = vi.fn();

    act(() => {
      result.current.registerActions([
        { id: "new-task", label: "New Task", group: "Tasks", keywords: ["create", "prompt"], run: runTask },
        { id: "open-settings", label: "Open Settings", group: "System", keywords: ["prefs"], run: runSettings },
      ]);
    });

    expect(result.current.filteredActions).toHaveLength(2);

    act(() => result.current.setQuery("prompt"));
    expect(result.current.filteredActions.map((a) => a.id)).toEqual(["new-task"]);

    act(() => result.current.setQuery("system"));
    expect(result.current.filteredActions.map((a) => a.id)).toEqual(["open-settings"]);
  });

  it("executes a registered action and closes the palette", () => {
    const { result } = renderHook(() => useCommandPalette());
    const runFn = vi.fn();

    act(() => {
      result.current.setOpen(true);
      result.current.registerAction({ id: "cmd-1", label: "Run", run: runFn });
    });

    let executed = false;
    act(() => {
      executed = result.current.executeAction("cmd-1");
    });

    expect(executed).toBe(true);
    expect(runFn).toHaveBeenCalledTimes(1);
    expect(result.current.open).toBe(false);
    expect(result.current.executeAction("missing")).toBe(false);
  });
});
