import type { HTMLAttributes, ReactNode } from "react";
import { AlertTriangle, CheckCircle2, CircleDot, Info, XCircle } from "lucide-react";
import { cn } from "../../utils/cn";

export type BadgeVariant = "neutral" | "info" | "success" | "warning" | "danger";
export type BadgeSize = "sm" | "md";

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  size?: BadgeSize;
  icon?: ReactNode;
  children: ReactNode;
}

const VARIANT_STYLES: Record<BadgeVariant, string> = {
  neutral: "bg-surface text-text border-border",
  info: "bg-info/15 text-info border-info/30",
  success: "bg-success/15 text-success border-success/30",
  warning: "bg-warning/15 text-warning border-warning/30",
  danger: "bg-danger/15 text-danger border-danger/30",
};

const DEFAULT_ICONS: Record<BadgeVariant, ReactNode> = {
  neutral: <CircleDot className="h-3.5 w-3.5 shrink-0" />,
  info: <Info className="h-3.5 w-3.5 shrink-0" />,
  success: <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />,
  warning: <AlertTriangle className="h-3.5 w-3.5 shrink-0" />,
  danger: <XCircle className="h-3.5 w-3.5 shrink-0" />,
};

const SIZE_STYLES: Record<BadgeSize, string> = {
  sm: "px-2 py-0.5 text-xs gap-1",
  md: "px-2.5 py-1 text-xs font-medium gap-1.5",
};

/**
 * Status badge that always pairs color with an icon for color-blind accessibility.
 */
export function Badge({
  variant = "neutral",
  size = "md",
  icon,
  children,
  className,
  ...rest
}: BadgeProps) {
  const renderedIcon = icon ?? DEFAULT_ICONS[variant];

  return (
    <span
      data-variant={variant}
      className={cn(
        "inline-flex items-center rounded-full border font-sans leading-tight",
        VARIANT_STYLES[variant],
        SIZE_STYLES[size],
        className,
      )}
      {...rest}
    >
      <span aria-hidden="true" className="inline-flex items-center">
        {renderedIcon}
      </span>
      <span>{children}</span>
    </span>
  );
}
