"use client";

import {
  cloneElement,
  isValidElement,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type HTMLAttributes,
  type ReactElement,
  type ReactNode,
} from "react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { useControllable } from "../../utils/use-controllable";

export type PopoverPlacement = "top" | "bottom" | "left" | "right";

export interface PopoverRect {
  top: number;
  left: number;
  right: number;
  bottom: number;
  width: number;
  height: number;
}

export interface PopoverPosition {
  top: number;
  left: number;
  placement: PopoverPlacement;
}

/**
 * Computes an auto-flipped, viewport-clamped fixed position for a floating popover.
 */
export function clampPopoverPosition(
  triggerRect: PopoverRect,
  contentSize: { width: number; height: number },
  viewport: { width: number; height: number },
  preferred: PopoverPlacement = "bottom",
  offset = 8,
  padding = 8,
): PopoverPosition {
  let placement = preferred;

  if (
    placement === "bottom" &&
    triggerRect.bottom + offset + contentSize.height > viewport.height - padding &&
    triggerRect.top - offset - contentSize.height >= padding
  ) {
    placement = "top";
  } else if (
    placement === "top" &&
    triggerRect.top - offset - contentSize.height < padding &&
    triggerRect.bottom + offset + contentSize.height <= viewport.height - padding
  ) {
    placement = "bottom";
  } else if (
    placement === "right" &&
    triggerRect.right + offset + contentSize.width > viewport.width - padding &&
    triggerRect.left - offset - contentSize.width >= padding
  ) {
    placement = "left";
  } else if (
    placement === "left" &&
    triggerRect.left - offset - contentSize.width < padding &&
    triggerRect.right + offset + contentSize.width <= viewport.width - padding
  ) {
    placement = "right";
  }

  let top = triggerRect.bottom + offset;
  let left = triggerRect.left + triggerRect.width / 2 - contentSize.width / 2;

  if (placement === "top") {
    top = triggerRect.top - contentSize.height - offset;
  } else if (placement === "left") {
    top = triggerRect.top + triggerRect.height / 2 - contentSize.height / 2;
    left = triggerRect.left - contentSize.width - offset;
  } else if (placement === "right") {
    top = triggerRect.top + triggerRect.height / 2 - contentSize.height / 2;
    left = triggerRect.right + offset;
  }

  const maxLeft = Math.max(padding, viewport.width - contentSize.width - padding);
  const maxTop = Math.max(padding, viewport.height - contentSize.height - padding);

  return {
    top: Math.min(maxTop, Math.max(padding, top)),
    left: Math.min(maxLeft, Math.max(padding, left)),
    placement,
  };
}

export interface PopoverProps extends Omit<HTMLAttributes<HTMLDivElement>, "content"> {
  /** Trigger element (typically a button) that toggles the popover. */
  trigger: ReactElement<Record<string, unknown>>;
  /** Controlled open state. */
  open?: boolean;
  /** Initial open state for uncontrolled usage. */
  defaultOpen?: boolean;
  /** Called when open state changes. */
  onOpenChange?: (open: boolean) => void;
  /** Preferred placement relative to the trigger. */
  placement?: PopoverPlacement;
  /** Pixel gap between trigger and popover surface. */
  offset?: number;
  /** Popover body content. */
  children: ReactNode;
}

/**
 * Floating popover panel with automatic viewport-boundary flipping and clamping.
 */
export function Popover({
  trigger,
  open: controlledOpen,
  defaultOpen = false,
  onOpenChange,
  placement = "bottom",
  offset = 8,
  className,
  children,
  ...rest
}: PopoverProps) {
  const [open, setOpen] = useControllable<boolean>({
    value: controlledOpen,
    defaultValue: defaultOpen,
    onChange: onOpenChange,
  });

  const contentId = useStableId("popover-content");
  const triggerWrapRef = useRef<HTMLSpanElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);
  const [coords, setCoords] = useState<PopoverPosition>({ top: 0, left: 0, placement });

  const updatePosition = useCallback(() => {
    const triggerEl = triggerWrapRef.current;
    const contentEl = contentRef.current;
    if (!triggerEl || !contentEl) return;

    const triggerRect = triggerEl.getBoundingClientRect();
    const contentRect = contentEl.getBoundingClientRect();
    const next = clampPopoverPosition(
      triggerRect,
      { width: contentRect.width || 240, height: contentRect.height || 120 },
      { width: window.innerWidth, height: window.innerHeight },
      placement,
      offset,
    );
    setCoords(next);
  }, [offset, placement]);

  useLayoutEffect(() => {
    if (!open) return;
    updatePosition();
  }, [open, updatePosition]);

  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
      }
    };
    const handlePointerDown = (event: MouseEvent) => {
      const target = event.target as Node | null;
      if (
        target &&
        !triggerWrapRef.current?.contains(target) &&
        !contentRef.current?.contains(target)
      ) {
        setOpen(false);
      }
    };

    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", updatePosition, true);
    document.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handlePointerDown);

    return () => {
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", updatePosition, true);
      document.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handlePointerDown);
    };
  }, [open, setOpen, updatePosition]);

  const enhancedTrigger = isValidElement(trigger)
    ? cloneElement(trigger, {
        "aria-expanded": open,
        "aria-controls": open ? contentId : undefined,
        onClick: (event: unknown) => {
          const orig = trigger.props.onClick as ((e: unknown) => void) | undefined;
          orig?.(event);
          setOpen(!open);
        },
      })
    : trigger;

  return (
    <span ref={triggerWrapRef} className="relative inline-block">
      {enhancedTrigger}
      {open ? (
        <div
          ref={contentRef}
          id={contentId}
          role="dialog"
          aria-label="Popover"
          data-placement={coords.placement}
          style={{ top: coords.top, left: coords.left }}
          className={cn(
            "fixed z-50 min-w-[12rem] max-w-xs rounded-lg border border-border bg-surface-elevated p-3 text-sm text-text shadow-popover",
            className,
          )}
          {...rest}
        >
          {children}
        </div>
      ) : null}
    </span>
  );
}
