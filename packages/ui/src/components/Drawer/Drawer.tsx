"use client";

import {
  useEffect,
  useRef,
  type HTMLAttributes,
  type ReactNode,
  type TouchEvent,
} from "react";
import { X } from "lucide-react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass, getFocusableElements, trapFocus } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export type DrawerSide = "left" | "right" | "bottom";

export interface DrawerProps extends HTMLAttributes<HTMLDivElement> {
  /** Controlled open state. */
  open?: boolean;
  /** Initial open state for uncontrolled usage. */
  defaultOpen?: boolean;
  /** Called when open state changes. */
  onOpenChange?: (open: boolean) => void;
  /** Edge from which the drawer slides in. */
  side?: DrawerSide;
  /** Optional heading displayed in the drawer header. */
  title?: string;
  /** Optional supporting description under the heading. */
  description?: string;
  /** Close when clicking the backdrop overlay. */
  closeOnBackdropClick?: boolean;
  /** Close on swipe gesture toward the drawer's edge. */
  closeOnSwipe?: boolean;
  children: ReactNode;
}

const SIDE_PANEL_CLASSES: Record<DrawerSide, string> = {
  right: "inset-y-0 right-0 h-full w-full max-w-md border-l",
  left: "inset-y-0 left-0 h-full w-full max-w-md border-r",
  bottom: "inset-x-0 bottom-0 max-h-[85vh] w-full rounded-t-xl border-t",
};

/**
 * Accessible slide-over drawer panel with focus trap, Escape key, and swipe-to-close support.
 */
export function Drawer({
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  side = "right",
  title,
  description,
  closeOnBackdropClick = true,
  closeOnSwipe = true,
  className,
  children,
  "aria-label": ariaLabel,
  ...rest
}: DrawerProps) {
  const [open, setOpen] = useControllable<boolean>({
    value: controlledOpen,
    defaultValue: defaultOpen,
    onChange: onOpenChange,
  });

  const panelRef = useRef<HTMLDivElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const touchStartRef = useRef<{ x: number; y: number } | null>(null);

  const titleId = useStableId("drawer-title");
  const descId = useStableId("drawer-desc");

  useEffect(() => {
    if (!open) return;
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const panel = panelRef.current;
    if (!panel) return;

    const focusables = getFocusableElements(panel);
    if (focusables[0]) {
      focusables[0].focus();
    } else {
      panel.focus();
    }

    const releaseTrap = trapFocus(panel);
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.stopPropagation();
        setOpen(false);
      }
    };
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      releaseTrap();
      document.removeEventListener("keydown", handleKeyDown);
      previousFocusRef.current?.focus();
    };
  }, [open, setOpen]);

  const handleTouchStart = (event: TouchEvent<HTMLDivElement>) => {
    if (!closeOnSwipe) return;
    const touch = event.touches[0];
    if (touch) {
      touchStartRef.current = { x: touch.clientX, y: touch.clientY };
    }
  };

  const handleTouchEnd = (event: TouchEvent<HTMLDivElement>) => {
    if (!closeOnSwipe || !touchStartRef.current) return;
    const touch = event.changedTouches[0];
    if (!touch) return;

    const dx = touch.clientX - touchStartRef.current.x;
    const dy = touch.clientY - touchStartRef.current.y;
    touchStartRef.current = null;

    const threshold = 60;
    if (side === "right" && dx > threshold) setOpen(false);
    if (side === "left" && dx < -threshold) setOpen(false);
    if (side === "bottom" && dy > threshold) setOpen(false);
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex">
      <div
        aria-hidden="true"
        onClick={() => closeOnBackdropClick && setOpen(false)}
        className="fixed inset-0 bg-black/45 transition-opacity duration-normal"
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={title ? titleId : undefined}
        aria-describedby={description ? descId : undefined}
        aria-label={!title ? (ariaLabel ?? "Drawer") : undefined}
        tabIndex={-1}
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
        className={cn(
          "fixed z-10 flex flex-col border-border bg-surface-elevated text-text shadow-popover outline-none transition-transform duration-normal",
          SIDE_PANEL_CLASSES[side],
          className,
        )}
        {...rest}
      >
        <div className="flex items-start justify-between gap-3 border-b border-border px-5 py-4">
          <div className="min-w-0 flex-1 space-y-1">
            {title ? (
              <h2 id={titleId} className="break-words text-base font-semibold text-text">
                {title}
              </h2>
            ) : null}
            {description ? (
              <p id={descId} className="break-words text-xs text-text-muted">
                {description}
              </p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={() => setOpen(false)}
            aria-label="Close drawer"
            className={cn(
              "rounded-md p-1.5 text-text-muted hover:bg-surface hover:text-text",
              focusRingClass,
            )}
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto px-5 py-4">{children}</div>
      </div>
    </div>
  );
}
