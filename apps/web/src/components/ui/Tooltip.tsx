/**
 * Accessible Tooltip primitive re-exported and adapted from @agent/ui.
 */

"use client";

import { Tooltip as UiTooltip, type TooltipPlacement, type TooltipProps as UiTooltipProps } from "@agent/ui";
import { isValidElement, type ReactElement, type ReactNode } from "react";

export type TooltipSide = TooltipPlacement;

export interface TooltipProps {
  readonly content: ReactNode;
  readonly side?: TooltipSide;
  readonly placement?: TooltipPlacement;
  readonly delayMs?: number;
  readonly delay?: number;
  readonly disabled?: boolean;
  readonly className?: string;
  readonly children: ReactNode;
}

/** Hover- and focus-accessible tooltip backed by @agent/ui. */
export function Tooltip({
  content,
  side = "top",
  placement,
  delayMs = 150,
  delay,
  disabled = false,
  className,
  children,
}: TooltipProps) {
  const target = (isValidElement(children) ? (
    children
  ) : (
    <span className="inline-flex">{children}</span>
  )) as UiTooltipProps["children"];

  return (
    <UiTooltip
      content={content}
      placement={placement ?? side}
      delay={delay ?? delayMs}
      disabled={disabled}
      className={className}
    >
      {target}
    </UiTooltip>
  );
}
