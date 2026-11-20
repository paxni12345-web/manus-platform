/**
 * Accessible Tooltip primitive triggered on hover and keyboard focus.
 *
 * Purpose: Provide non-interactive supplementary descriptions linked via aria-describedby.
 * Constraints: Zero `any`, Escape key dismissal, < 200 LOC.
 */

"use client";

import { clsx } from "clsx";
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { twMerge } from "tailwind-merge";

export type TooltipSide = "top" | "bottom" | "left" | "right";

export interface TooltipProps {
  readonly content: ReactNode;
  readonly side?: TooltipSide;
  readonly delayMs?: number;
  readonly disabled?: boolean;
  readonly className?: string;
  readonly children: ReactNode;
}

const POSITION_CLASSES: Readonly<Record<TooltipSide, string>> = {
  top: "bottom-full left-1/2 -translate-x-1/2 mb-2",
  bottom: "top-full left-1/2 -translate-x-1/2 mt-2",
  left: "right-full top-1/2 -translate-y-1/2 mr-2",
  right: "left-full top-1/2 -translate-y-1/2 ml-2",
};

/** Hover- and focus-accessible tooltip wrapper with Escape dismissal. */
export function Tooltip({
  content,
  side = "top",
  delayMs = 150,
  disabled = false,
  className,
  children,
}: TooltipProps) {
  const [visible, setVisible] = useState(false);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const tooltipId = useId();

  const clearTimer = (): void => {
    if (timerRef.current) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  };

  const show = (): void => {
    if (disabled) return;
    clearTimer();
    if (delayMs <= 0) {
      setVisible(true);
      return;
    }
    timerRef.current = setTimeout(() => setVisible(true), delayMs);
  };

  const hide = (): void => {
    clearTimer();
    setVisible(false);
  };

  useEffect(() => clearTimer, []);

  useEffect(() => {
    if (!visible) return;
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") hide();
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  });

  return (
    <span
      className="relative inline-flex"
      onMouseEnter={show}
      onMouseLeave={hide}
      onFocus={show}
      onBlur={hide}
    >
      <span aria-describedby={visible ? tooltipId : undefined} className="inline-flex">
        {children}
      </span>
      {visible && !disabled && (
        <span
          id={tooltipId}
          role="tooltip"
          className={twMerge(
            clsx(
              "pointer-events-none absolute z-50 whitespace-nowrap rounded-md border border-border",
              "bg-slate-900 px-2.5 py-1 text-xs font-medium text-white shadow-popover",
              "dark:bg-surface-elevated dark:text-text",
              POSITION_CLASSES[side],
              className,
            ),
          )}
        >
          {content}
        </span>
      )}
    </span>
  );
}
