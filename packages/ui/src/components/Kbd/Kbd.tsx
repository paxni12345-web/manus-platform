import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "../../utils/cn";

export type KbdSize = "sm" | "md";
export type KbdVariant = "default" | "outline";

export interface KbdProps extends HTMLAttributes<HTMLElement> {
  /** Optional list of key labels rendered as separate keycaps joined with "+". */
  keys?: string[];
  /** Visual size preset. */
  size?: KbdSize;
  /** Visual style variant. */
  variant?: KbdVariant;
  children?: ReactNode;
}

const SIZE_CLASSES: Record<KbdSize, string> = {
  sm: "min-w-[1.25rem] px-1 py-0.5 text-[11px] leading-none",
  md: "min-w-[1.5rem] px-1.5 py-1 text-xs leading-none",
};

const VARIANT_CLASSES: Record<KbdVariant, string> = {
  default:
    "border border-border bg-surface-elevated text-text shadow-[0_1px_0_1px_rgb(var(--color-border))]",
  outline: "border border-border bg-transparent text-text-muted",
};

/**
 * Renders keyboard shortcut keycaps in a monospace font.
 */
export function Kbd({
  keys,
  size = "md",
  variant = "default",
  className,
  children,
  ...rest
}: KbdProps) {
  const keyClass = cn(
    "inline-flex items-center justify-center rounded-sm font-mono font-medium select-none",
    SIZE_CLASSES[size],
    VARIANT_CLASSES[variant],
  );

  if (keys && keys.length > 0) {
    return (
      <span className={cn("inline-flex items-center gap-1", className)} {...rest}>
        {keys.map((key, index) => (
          <span key={`${key}-${index}`} className="inline-flex items-center gap-1">
            {index > 0 ? (
              <span aria-hidden="true" className="text-xs text-text-muted">
                +
              </span>
            ) : null}
            <kbd className={keyClass}>{key}</kbd>
          </span>
        ))}
      </span>
    );
  }

  return (
    <kbd className={cn(keyClass, className)} {...rest}>
      {children}
    </kbd>
  );
}
