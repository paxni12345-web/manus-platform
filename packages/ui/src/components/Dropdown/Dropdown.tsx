"use client";

import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
  type ReactNode,
} from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "../../utils/cn";
import { useStableId } from "../../utils/a11y";
import { focusRingClass } from "../../utils/focus";

export interface DropdownItem {
  id: string;
  label: ReactNode;
  icon?: ReactNode;
  disabled?: boolean;
  danger?: boolean;
  onSelect?: () => void;
}

export interface DropdownProps {
  label: ReactNode;
  items: DropdownItem[];
  align?: "start" | "end";
  disabled?: boolean;
  className?: string;
}

export function Dropdown({
  label,
  items,
  align = "start",
  disabled = false,
  className,
}: DropdownProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const menuId = useStableId("dropdown-menu");

  const enabledIndices = items
    .map((item, idx) => (item.disabled ? -1 : idx))
    .filter((idx) => idx !== -1);

  useEffect(() => {
    if (!open) return;
    const handleOutside = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [open]);

  const focusEnabledAt = (pos: number) => {
    const idx = enabledIndices[pos];
    if (idx !== undefined) {
      itemRefs.current[idx]?.focus();
    }
  };

  const openAndFocus = (pos: number) => {
    setOpen(true);
    requestAnimationFrame(() => focusEnabledAt(pos));
  };

  const closeMenu = (restoreFocus = true) => {
    setOpen(false);
    if (restoreFocus) triggerRef.current?.focus();
  };

  const handleTriggerKeyDown = (event: ReactKeyboardEvent<HTMLButtonElement>) => {
    if (disabled) return;
    if (event.key === "ArrowDown" || event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (open) {
        focusEnabledAt(0);
      } else {
        openAndFocus(0);
      }
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      openAndFocus(enabledIndices.length - 1);
    } else if (event.key === "Escape" && open) {
      event.preventDefault();
      closeMenu(true);
    }
  };

  const handleItemKeyDown = (event: ReactKeyboardEvent<HTMLButtonElement>, idx: number) => {
    const pos = enabledIndices.indexOf(idx);
    if (pos === -1) return;

    if (event.key === "ArrowDown") {
      event.preventDefault();
      focusEnabledAt((pos + 1) % enabledIndices.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      focusEnabledAt((pos - 1 + enabledIndices.length) % enabledIndices.length);
    } else if (event.key === "Home") {
      event.preventDefault();
      focusEnabledAt(0);
    } else if (event.key === "End") {
      event.preventDefault();
      focusEnabledAt(enabledIndices.length - 1);
    } else if (event.key === "Escape") {
      event.preventDefault();
      closeMenu(true);
    } else if (event.key === "Tab") {
      setOpen(false);
    }
  };

  return (
    <div ref={rootRef} className={cn("relative inline-block", className)}>
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        onClick={() => (open ? closeMenu(false) : openAndFocus(0))}
        onKeyDown={handleTriggerKeyDown}
        className={cn(
          "inline-flex items-center gap-2 rounded-md border border-border bg-surface px-3 py-2 text-sm font-medium text-text hover:bg-surface-elevated transition-colors",
          "disabled:opacity-50 disabled:pointer-events-none",
          focusRingClass,
        )}
      >
        <span>{label}</span>
        <ChevronDown
          className={cn("h-4 w-4 text-text-muted transition-transform", open && "rotate-180")}
          aria-hidden="true"
        />
      </button>

      {open && (
        <div
          id={menuId}
          role="menu"
          className={cn(
            "absolute z-50 mt-1.5 min-w-[180px] rounded-lg border border-border bg-surface-elevated p-1 shadow-popover",
            align === "end" ? "right-0" : "left-0",
          )}
        >
          {items.map((item, idx) => (
            <button
              key={item.id}
              ref={(el) => {
                itemRefs.current[idx] = el;
              }}
              type="button"
              role="menuitem"
              disabled={item.disabled}
              onClick={() => {
                if (item.disabled) return;
                item.onSelect?.();
                closeMenu(true);
              }}
              onKeyDown={(e) => handleItemKeyDown(e, idx)}
              className={cn(
                "flex w-full items-center gap-2 rounded-md px-2.5 py-1.5 text-left text-sm transition-colors",
                "hover:bg-surface focus:bg-surface focus:outline-none",
                "disabled:opacity-50 disabled:pointer-events-none",
                item.danger ? "text-danger" : "text-text",
              )}
            >
              {item.icon && <span className="shrink-0">{item.icon}</span>}
              <span className="truncate">{item.label}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
