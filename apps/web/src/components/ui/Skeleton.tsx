/**
 * Accessible Skeleton loading placeholder primitive.
 *
 * Purpose: Render pulse-animated placeholders for loading.tsx and async panels.
 * Constraints: Zero `any`, obeys prefers-reduced-motion via CSS, < 200 LOC.
 */

import { clsx } from "clsx";
import type { CSSProperties, HTMLAttributes } from "react";
import { twMerge } from "tailwind-merge";

export type SkeletonVariant = "text" | "rect" | "circle";

export interface SkeletonProps extends HTMLAttributes<HTMLDivElement> {
  readonly variant?: SkeletonVariant;
  readonly width?: string | number;
  readonly height?: string | number;
  readonly lines?: number;
  readonly animated?: boolean;
  readonly label?: string;
}

const VARIANT_CLASSES: Readonly<Record<SkeletonVariant, string>> = {
  text: "h-4 w-full rounded-sm",
  rect: "h-24 w-full rounded-md",
  circle: "h-10 w-10 rounded-full",
};

/** Accessible pulse-animated skeleton placeholder supporting multi-line text blocks. */
export function Skeleton({
  variant = "rect",
  width,
  height,
  lines = 1,
  animated = true,
  label,
  style,
  className,
  ...rest
}: SkeletonProps) {
  const inlineStyle: CSSProperties = {
    ...(width !== undefined ? { width } : {}),
    ...(height !== undefined ? { height } : {}),
    ...style,
  };

  const baseClass = twMerge(
    clsx(
      "bg-surface-elevated",
      animated && "animate-pulse",
      VARIANT_CLASSES[variant],
      className,
    ),
  );

  if (variant === "text" && lines > 1) {
    return (
      <div
        role={label ? "status" : undefined}
        aria-label={label}
        aria-hidden={label ? undefined : true}
        className="flex flex-col gap-2"
        {...rest}
      >
        {Array.from({ length: lines }, (_, index) => (
          <div
            key={index}
            style={index === lines - 1 ? { ...inlineStyle, width: "75%" } : inlineStyle}
            className={baseClass}
          />
        ))}
      </div>
    );
  }

  return (
    <div
      role={label ? "status" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      style={inlineStyle}
      className={baseClass}
      {...rest}
    />
  );
}
