/**
 * Accessible Button primitive supporting variants, sizes, and loading state.
 *
 * Purpose: Provide standardized interactive button styling using design tokens from tailwind.config.ts.
 * Constraints: Zero `any`, React 19 ref-as-prop compatible, < 200 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Loader2 } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode, Ref } from "react";
import { twMerge } from "tailwind-merge";

export type ButtonVariant = "primary" | "secondary" | "outline" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg" | "icon";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  readonly variant?: ButtonVariant;
  readonly size?: ButtonSize;
  readonly loading?: boolean;
  readonly leftIcon?: ReactNode;
  readonly rightIcon?: ReactNode;
  readonly ref?: Ref<HTMLButtonElement>;
}

const VARIANT_CLASSES: Readonly<Record<ButtonVariant, string>> = {
  primary:
    "bg-primary text-primary-foreground hover:bg-primary/90 border border-transparent shadow-sm",
  secondary:
    "bg-surface-elevated text-text hover:bg-border/60 border border-border",
  outline:
    "bg-transparent text-text hover:bg-surface-elevated border border-border",
  ghost:
    "bg-transparent text-text hover:bg-surface-elevated border border-transparent",
  danger:
    "bg-danger text-white hover:bg-danger/90 border border-transparent shadow-sm",
};

const SIZE_CLASSES: Readonly<Record<ButtonSize, string>> = {
  sm: "h-8 px-3 text-xs gap-1.5 rounded-sm",
  md: "h-9 px-4 text-sm gap-2 rounded-md",
  lg: "h-11 px-5 text-base gap-2 rounded-lg",
  icon: "h-9 w-9 p-0 rounded-md",
};

/** Reusable accessible button with loading spinner and keyboard focus styles. */
export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  type = "button",
  leftIcon,
  rightIcon,
  children,
  className,
  ref,
  ...rest
}: ButtonProps) {
  const isDisabled = disabled || loading;

  return (
    <button
      ref={ref}
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={twMerge(
        clsx(
          "inline-flex items-center justify-center font-medium transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2",
          "disabled:pointer-events-none disabled:opacity-50 select-none",
          VARIANT_CLASSES[variant],
          SIZE_CLASSES[size],
          className,
        ),
      )}
      {...rest}
    >
      {loading ? (
        <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" />
      ) : (
        leftIcon && <span className="inline-flex shrink-0" aria-hidden="true">{leftIcon}</span>
      )}
      {children}
      {!loading && rightIcon && (
        <span className="inline-flex shrink-0" aria-hidden="true">{rightIcon}</span>
      )}
    </button>
  );
}
