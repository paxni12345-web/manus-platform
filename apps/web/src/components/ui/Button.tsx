/**
 * Accessible Button primitive re-exported and adapted from @agent/ui.
 */

"use client";

import {
  Button as UiButton,
  type ButtonProps as UiButtonProps,
  type ButtonSize as UiButtonSize,
  type ButtonVariant as UiButtonVariant,
} from "@agent/ui";
import type { ReactNode, Ref } from "react";

export type ButtonVariant = UiButtonVariant | "outline";
export type ButtonSize = UiButtonSize | "icon";

export interface ButtonProps extends Omit<UiButtonProps, "variant" | "size"> {
  readonly variant?: ButtonVariant;
  readonly size?: ButtonSize;
  readonly leftIcon?: ReactNode;
  readonly rightIcon?: ReactNode;
  readonly ref?: Ref<HTMLButtonElement>;
}

/** Reusable accessible button backed by @agent/ui. */
export function Button({
  variant = "primary",
  size = "md",
  leftIcon,
  rightIcon,
  icon,
  iconPosition,
  className,
  children,
  ...rest
}: ButtonProps) {
  const mappedVariant: UiButtonVariant = variant === "outline" ? "secondary" : variant;
  const mappedSize: UiButtonSize = size === "icon" ? "sm" : size;
  const resolvedIcon = icon ?? leftIcon ?? rightIcon;
  const resolvedPos = iconPosition ?? (rightIcon && !leftIcon ? "end" : "start");
  const sizeClass = size === "icon" ? "h-9 w-9 px-0" : undefined;

  return (
    <UiButton
      variant={mappedVariant}
      size={mappedSize}
      icon={resolvedIcon}
      iconPosition={resolvedPos}
      className={[sizeClass, className].filter(Boolean).join(" ") || undefined}
      {...rest}
    >
      {children}
    </UiButton>
  );
}
