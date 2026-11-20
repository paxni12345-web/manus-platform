/**
 * Accessible Dropdown menu primitive with WAI-ARIA menu keyboard navigation.
 *
 * Purpose: Render action menus for TopBar, LanguageSwitcher, ThemeToggle, and TaskList actions.
 * Constraints: Zero `any`, Arrow/Home/End/Escape support, outside-click dismissal, < 200 LOC.
 */

"use client";

import { clsx } from "clsx";
import { ChevronDown } from "lucide-react";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { twMerge } from "tailwind-merge";

export interface DropdownItem {
  readonly id: string;
  readonly label: ReactNode;
  readonly icon?: ReactNode;
  readonly disabled?: boolean;
  readonly danger?: boolean;
  readonly onSelect?: () => void;
}

export interface DropdownProps {
  readonly triggerLabel: ReactNode;
  readonly items: readonly DropdownItem[];
  readonly align?: "start" | "end";
  readonly menuLabel?: string;
  readonly onSelect?: (id: string) => void;
  readonly disabled?: boolean;
  readonly className?: string;
  readonly triggerClassName?: string;
}

/** Accessible dropdown menu with keyboard focus management and outside-click close. */
export function Dropdown({
  triggerLabel,
  items,
  align = "end",
  menuLabel,
  onSelect,
  disabled = false,
  className,
  triggerClassName,
}: DropdownProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const menuId = useId();

  useEffect(() => {
    if (!open) return;
    const handlePointerDown = (event: PointerEvent): void => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    const handleEscape = (event: globalThis.KeyboardEvent): void => {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [open]);

  useEffect(() => {
    if (!open || !menuRef.current) return;
    const firstItem = menuRef.current.querySelector<HTMLButtonElement>(
      '[role="menuitem"]:not([disabled])',
    );
    firstItem?.focus();
  }, [open]);

  const handleMenuKeyDown = (event: KeyboardEvent<HTMLDivElement>): void => {
    const container = menuRef.current;
    if (!container) return;
    const enabled = Array.from(
      container.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not([disabled])'),
    );
    if (enabled.length === 0) return;
    const idx = enabled.indexOf(document.activeElement as HTMLButtonElement);

    if (event.key === "ArrowDown") {
      event.preventDefault();
      enabled[(idx + 1) % enabled.length]?.focus();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      enabled[(idx - 1 + enabled.length) % enabled.length]?.focus();
    } else if (event.key === "Home") {
      event.preventDefault();
      enabled[0]?.focus();
    } else if (event.key === "End") {
      event.preventDefault();
      enabled[enabled.length - 1]?.focus();
    } else if (event.key === "Tab") {
      setOpen(false);
    }
  };

  return (
    <div ref={rootRef} className={twMerge(clsx("relative inline-flex", className))}>
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpen((prev) => !prev)}
        className={twMerge(
          clsx(
            "inline-flex h-9 items-center gap-1.5 rounded-md border border-border bg-surface px-3 text-sm font-medium text-text",
            "hover:bg-surface-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
            "disabled:pointer-events-none disabled:opacity-50",
            triggerClassName,
          ),
        )}
      >
        <span>{triggerLabel}</span>
        <ChevronDown className="h-4 w-4 text-text-muted" aria-hidden="true" />
      </button>

      {open && (
        <div
          ref={menuRef}
          id={menuId}
          role="menu"
          tabIndex={-1}
          aria-label={menuLabel}
          onKeyDown={handleMenuKeyDown}
          className={clsx(
            "absolute top-full z-50 mt-1.5 min-w-[11rem] rounded-lg border border-border bg-surface p-1 shadow-popover focus:outline-none",
            align === "end" ? "right-0" : "left-0",
          )}
        >
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              role="menuitem"
              disabled={item.disabled}
              onClick={() => {
                item.onSelect?.();
                onSelect?.(item.id);
                setOpen(false);
                triggerRef.current?.focus();
              }}
              className={clsx(
                "flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-sm transition-colors",
                "focus-visible:outline-none focus-visible:bg-surface-elevated",
                "disabled:pointer-events-none disabled:opacity-50",
                item.danger
                  ? "text-danger hover:bg-danger/10"
                  : "text-text hover:bg-surface-elevated",
              )}
            >
              {item.icon && (
                <span className="inline-flex shrink-0" aria-hidden="true">
                  {item.icon}
                </span>
              )}
              <span className="truncate">{item.label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
