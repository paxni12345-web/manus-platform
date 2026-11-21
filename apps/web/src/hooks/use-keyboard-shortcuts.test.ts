/**
 * Unit tests for useKeyboardShortcuts hook.
 *
 * Purpose: Verify shortcut matching, IME composition guards (isComposing / keyCode 229),
 * and input/textarea/contenteditable target filtering.
 */

import { renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useKeyboardShortcuts } from "./use-keyboard-shortcuts";

describe("useKeyboardShortcuts", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  it("fires handler for matching modKey shortcut and prevents default", () => {
    const handler = vi.fn();
    renderHook(() =>
      useKeyboardShortcuts([{ key: "k", modKey: true, handler }]),
    );

    const evt = new KeyboardEvent("keydown", {
      key: "k",
      metaKey: true,
      cancelable: true,
    });
    window.dispatchEvent(evt);

    expect(handler).toHaveBeenCalledTimes(1);
    expect(evt.defaultPrevented).toBe(true);
  });

  it("ignores events during IME composition (isComposing=true or keyCode=229)", () => {
    const handler = vi.fn();
    renderHook(() =>
      useKeyboardShortcuts([{ key: "k", modKey: true, handler }]),
    );

    const composingEvt = new KeyboardEvent("keydown", {
      key: "k",
      ctrlKey: true,
      isComposing: true,
    });
    window.dispatchEvent(composingEvt);

    const ime229Evt = new KeyboardEvent("keydown", {
      key: "k",
      ctrlKey: true,
      keyCode: 229,
    });
    window.dispatchEvent(ime229Evt);

    expect(handler).not.toHaveBeenCalled();
  });

  it("ignores events originating from input, textarea, and contenteditable targets", () => {
    const handler = vi.fn();
    renderHook(() =>
      useKeyboardShortcuts([{ key: "/", handler }]),
    );

    const input = document.createElement("input");
    const textarea = document.createElement("textarea");
    const editableDiv = document.createElement("div");
    editableDiv.setAttribute("contenteditable", "true");
    document.body.append(input, textarea, editableDiv);

    input.dispatchEvent(new KeyboardEvent("keydown", { key: "/", bubbles: true }));
    textarea.dispatchEvent(new KeyboardEvent("keydown", { key: "/", bubbles: true }));
    editableDiv.dispatchEvent(new KeyboardEvent("keydown", { key: "/", bubbles: true }));

    expect(handler).not.toHaveBeenCalled();

    const plainDiv = document.createElement("div");
    document.body.append(plainDiv);
    plainDiv.dispatchEvent(new KeyboardEvent("keydown", { key: "/", bubbles: true }));
    expect(handler).toHaveBeenCalledTimes(1);
  });
});
