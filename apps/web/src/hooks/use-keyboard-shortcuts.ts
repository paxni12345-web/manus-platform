/**
 * Global keyboard shortcuts hook with IME composition and editable target guards.
 *
 * Purpose: Safely bind global keydown shortcuts while ignoring IME composition (isComposing / keyCode 229)
 * and input/textarea/contenteditable elements.
 */

"use client";

import { useEffect, useRef } from "react";

export interface ShortcutBinding {
  readonly key: string;
  readonly modKey?: boolean;
  readonly metaKey?: boolean;
  readonly ctrlKey?: boolean;
  readonly shiftKey?: boolean;
  readonly altKey?: boolean;
  readonly allowInInput?: boolean;
  readonly preventDefault?: boolean;
  readonly handler: (event: KeyboardEvent) => void;
}

export interface UseKeyboardShortcutsOptions {
  readonly enabled?: boolean;
  readonly target?: Window | Document | null;
}

const EDITABLE_TAGS = new Set(["INPUT", "TEXTAREA", "SELECT"]);

/** Return true if the event occurs during an active IME composition session. */
export function isImeComposing(event: KeyboardEvent): boolean {
  return event.isComposing || event.keyCode === 229 || event.key === "Process";
}

/** Return true if the event target is an input, textarea, select, or contenteditable element. */
export function isEditableTarget(target: EventTarget | null): boolean {
  if (!target || typeof target !== "object") return false;
  const el = target as {
    readonly tagName?: string;
    readonly isContentEditable?: boolean;
    readonly getAttribute?: (name: string) => string | null;
  };
  if (el.tagName && EDITABLE_TAGS.has(el.tagName.toUpperCase())) {
    return true;
  }
  if (el.isContentEditable) {
    return true;
  }
  const attr = el.getAttribute?.("contenteditable");
  return attr === "" || attr === "true";
}

function matchesShortcut(event: KeyboardEvent, binding: ShortcutBinding): boolean {
  if (event.key.toLowerCase() !== binding.key.toLowerCase()) return false;
  if (binding.modKey !== undefined && (event.metaKey || event.ctrlKey) !== binding.modKey) {
    return false;
  }
  if (binding.metaKey !== undefined && event.metaKey !== binding.metaKey) return false;
  if (binding.ctrlKey !== undefined && event.ctrlKey !== binding.ctrlKey) return false;
  if (binding.shiftKey !== undefined && event.shiftKey !== binding.shiftKey) return false;
  if (binding.altKey !== undefined && event.altKey !== binding.altKey) return false;
  return true;
}

/** Register global keydown shortcuts with automatic IME and editable-element guards. */
export function useKeyboardShortcuts(
  bindings: readonly ShortcutBinding[],
  options: UseKeyboardShortcutsOptions = {},
): void {
  const { enabled = true, target } = options;
  const bindingsRef = useRef<readonly ShortcutBinding[]>(bindings);
  bindingsRef.current = bindings;

  useEffect(() => {
    if (!enabled) return undefined;
    const listenerTarget = target ?? (typeof window !== "undefined" ? window : null);
    if (!listenerTarget) return undefined;

    const onKeyDown = (rawEvent: Event): void => {
      const event = rawEvent as KeyboardEvent;
      if (isImeComposing(event)) return;

      for (const binding of bindingsRef.current) {
        if (!matchesShortcut(event, binding)) continue;
        if (!binding.allowInInput && isEditableTarget(event.target)) continue;
        if (binding.preventDefault !== false) {
          event.preventDefault();
        }
        binding.handler(event);
        break;
      }
    };

    listenerTarget.addEventListener("keydown", onKeyDown);
    return () => {
      listenerTarget.removeEventListener("keydown", onKeyDown);
    };
  }, [enabled, target]);
}
