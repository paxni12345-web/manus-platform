"use client";

import {
  cloneElement,
  forwardRef,
  isValidElement,
  type ButtonHTMLAttributes,
  type ReactElement,
  type ReactNode,
} from "react";
import { Loader2 } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  icon?: ReactNode;
  iconPosition?: "start" | "end";
  asChild?: boolean;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-primary text-primary-foreground hover:bg-primary/90 active:bg-primary/80 border border-transparent shadow-sm",
  secondary:
    "bg-surface text-text border border-border hover:bg-surface-elevated active:bg-surface-elevated/80",
  ghost:
    "bg-transparent text-text border border-transparent hover:bg-surface-elevated active:bg-surface-elevated/80",
  danger:
    "bg-danger text-danger-foreground hover:bg-danger/90 active:bg-danger/80 border border-transparent shadow-sm",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-xs gap-1.5 rounded-md",
  md: "h-10 px-4 text-sm gap-2 rounded-md",
  lg: "h-12 px-5 text-base gap-2.5 rounded-lg",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  {
    variant = "primary",
    size = "md",
    loading = false,
    icon,
    iconPosition = "start",
    asChild = false,
    disabled,
    className,
    children,
    type = "button",
    ...rest
  },
  ref,
) {
  const isDisabled = Boolean(disabled || loading);

  const classes = cn(
    "inline-flex items-center justify-center font-medium transition-colors duration-fast select-none",
    "disabled:opacity-50 disabled:pointer-events-none",
    focusRingClass,
    VARIANT_CLASSES[variant],
    SIZE_CLASSES[size],
    className,
  );

  const spinner = loading ? (
    <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" />
  ) : null;

  const iconEl = !loading && icon ? <span className="shrink-0">{icon}</span> : null;

  const content = (
    <>
      {spinner}
      {iconPosition === "start" && iconEl}
      {children}
      {iconPosition === "end" && iconEl}
    </>
  );

  if (asChild && isValidElement(children)) {
    const child = children as ReactElement<{
      className?: string;
      "aria-disabled"?: boolean;
      "aria-busy"?: boolean;
    }>;
    return cloneElement(child, {
      ...rest,
      className: cn(classes, child.props.className),
      "aria-disabled": isDisabled || undefined,
      "aria-busy": loading || undefined,
    });
  }

  return (
    <button
      ref={ref}
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={classes}
      {...rest}
    >
      {content}
    </button>
  );
});
