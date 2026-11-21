import type { CSSProperties, HTMLAttributes } from "react";
import { cn } from "../../utils/cn";

export type SkeletonVariant = "text" | "circular" | "rectangular";

export interface SkeletonProps extends HTMLAttributes<HTMLDivElement> {
  variant?: SkeletonVariant;
  width?: number | string;
  height?: number | string;
  lines?: number;
}

const VARIANT_CLASSES: Record<SkeletonVariant, string> = {
  text: "h-4 w-full rounded-sm",
  circular: "rounded-full",
  rectangular: "rounded-md",
};

function toCssSize(value: number | string | undefined): string | undefined {
  if (value === undefined) return undefined;
  return typeof value === "number" ? `${value}px` : value;
}

export function Skeleton({
  variant = "rectangular",
  width,
  height,
  lines = 1,
  className,
  style,
  "aria-label": ariaLabel,
  ...rest
}: SkeletonProps) {
  const inlineStyle: CSSProperties = {
    width: toCssSize(width),
    height: toCssSize(height),
    ...style,
  };

  const baseClass = cn(
    "bg-border/60 motion-safe:animate-pulse motion-reduce:animate-none",
    VARIANT_CLASSES[variant],
    className,
  );

  const a11yProps = ariaLabel
    ? { role: "status" as const, "aria-label": ariaLabel }
    : { "aria-hidden": true as const };

  if (variant === "text" && lines > 1) {
    return (
      <div className="flex flex-col gap-2" {...a11yProps} {...rest}>
        {Array.from({ length: lines }, (_, index) => (
          <div
            key={index}
            className={cn(baseClass, index === lines - 1 && "w-4/5")}
            style={inlineStyle}
          />
        ))}
      </div>
    );
  }

  return <div className={baseClass} style={inlineStyle} {...a11yProps} {...rest} />;
}
