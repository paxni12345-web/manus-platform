"use client";

import {
  cloneElement,
  isValidElement,
  useCallback,
  useEffect,
  useRef,
  useState,
  type HTMLAttributes,
  type KeyboardEvent,
  type MouseEvent as ReactMouseEvent,
  type ReactElement,
  type ReactNode,
} from "react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface MenuItem {
  id: string;
  label: ReactNode;
  icon?: ReactNode;
  shortcut?: string;
  danger?: boolean;
  disabled?: boolean;
  separatorBefore?: boolean;
  onSelect?: () => void;
}

export interface MenuProps extends Omit<HTMLAttributes<HTMLDivElement>, "onSelect"> {
  /** Menu items to render inside the popup menu. */
  items: MenuItem[];
  /** Optional trigger element (typically a button) for click-triggered action menus. */
  trigger?: ReactElement<Record<string, unknown>>;
  /** Controlled open state. */
  open?: boolean;
  /** Initial open state for uncontrolled usage. */
  defaultOpen?: boolean;
  /** Called when open state changes. */
  onOpenChange?: (open: boolean) => void;
  /** Optional context-menu target area (opens on right-click). */
  children?: ReactNode;
}

/**
 * Accessible action and context menu supporting trigger buttons, right-click, and arrow-key navigation.
 */
export function Menu({
  items,
  trigger,
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  className,
  children,
  ...rest
}: MenuProps) {
  const [open, setOpen] = useControllable<boolean>({
    value: controlledOpen,
    defaultValue: defaultOpen,
    onChange: onOpenChange,
  });

  const menuId = useStableId("menu");
  const containerRef = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const [contextCoords, setContextCoords] = useState<{ x: number; y: number } | null>(null);

  const enabledIndices = items
    .map((item, idx) => (!item.disabled ? idx : -1))
    .filter((idx) => idx !== -1);

  const focusItemAt = useCallback((index: number) => {
    itemRefs.current[index]?.focus();
  }, []);

  useEffect(() => {
    if (!open) return;
    const firstEnabled = enabledIndices[0];
    if (firstEnabled !== undefined) {
      requestAnimationFrame(() => focusItemAt(firstEnabled));
    }

    const handleKeyDown = (event: KeyboardEvent | globalThis.KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };
    const handlePointerDown = (event: MouseEvent) => {
      const target = event.target as Node | null;
      if (target && !containerRef.current?.contains(target)) {
        setOpen(false);
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handlePointerDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handlePointerDown);
    };
  }, [enabledIndices, focusItemAt, open, setOpen]);

  const handleContextMenu = (event: ReactMouseEvent<HTMLDivElement>) => {
    if (!children) return;
    event.preventDefault();
    setContextCoords({ x: event.clientX, y: event.clientY });
    setOpen(true);
  };

  const handleMenuKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (enabledIndices.length === 0) return;
    const activeIdx = itemRefs.current.findIndex((el) => el === document.activeElement);
    const currentPos = enabledIndices.indexOf(activeIdx);

    if (event.key === "ArrowDown") {
      event.preventDefault();
      const next = enabledIndices[(currentPos + 1) % enabledIndices.length];
      if (next !== undefined) focusItemAt(next);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      const prev =
        enabledIndices[(currentPos - 1 + enabledIndices.length) % enabledIndices.length];
      if (prev !== undefined) focusItemAt(prev);
    } else if (event.key === "Home") {
      event.preventDefault();
      const first = enabledIndices[0];
      if (first !== undefined) focusItemAt(first);
    } else if (event.key === "End") {
      event.preventDefault();
      const last = enabledIndices[enabledIndices.length - 1];
      if (last !== undefined) focusItemAt(last);
    }
  };

  const enhancedTrigger =
    trigger && isValidElement(trigger)
      ? cloneElement(trigger, {
          "aria-haspopup": "menu",
          "aria-expanded": open,
          "aria-controls": open ? menuId : undefined,
          onClick: (event: unknown) => {
            const orig = trigger.props.onClick as ((e: unknown) => void) | undefined;
            orig?.(event);
            setContextCoords(null);
            setOpen(!open);
          },
        })
      : trigger;

  return (
    <div
      ref={containerRef}
      onContextMenu={handleContextMenu}
      className={cn("relative inline-block", className)}
      {...rest}
    >
      {enhancedTrigger}
      {children}
      {open ? (
        <div
          id={menuId}
          role="menu"
          onKeyDown={handleMenuKeyDown}
          style={
            contextCoords
              ? { position: "fixed", left: contextCoords.x, top: contextCoords.y }
              : undefined
          }
          className={cn(
            "z-50 min-w-[12rem] rounded-lg border border-border bg-surface-elevated p-1 text-text shadow-popover",
            !contextCoords && "absolute left-0 top-full mt-1.5",
          )}
        >
          {items.map((item, idx) => (
            <div key={item.id}>
              {item.separatorBefore ? (
                <div role="separator" className="my-1 h-px bg-border" />
              ) : null}
              <button
                ref={(el) => {
                  itemRefs.current[idx] = el;
                }}
                type="button"
                role="menuitem"
                disabled={item.disabled}
                onClick={() => {
                  if (item.disabled) return;
                  item.onSelect?.();
                  setOpen(false);
                }}
                className={cn(
                  "flex w-full items-center justify-between gap-3 rounded-md px-2.5 py-1.5 text-left text-sm transition-colors duration-fast",
                  "hover:bg-surface disabled:cursor-not-allowed disabled:opacity-45",
                  item.danger ? "text-danger" : "text-text",
                  focusRingClass,
                )}
              >
                <span className="flex min-w-0 items-center gap-2">
                  {item.icon ? (
                    <span aria-hidden="true" className="shrink-0">
                      {item.icon}
                    </span>
                  ) : null}
                  <span className="truncate">{item.label}</span>
                </span>
                {item.shortcut ? (
                  <span className="shrink-0 font-mono text-xs text-text-muted">
                    {item.shortcut}
                  </span>
                ) : null}
              </button>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
