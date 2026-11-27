/**
 * Accessible Skeleton loading placeholder re-exported and adapted from @agent/ui.
 */

"use client";

import {
  Skeleton as UiSkeleton,
  type SkeletonProps as UiSkeletonProps,
  type SkeletonVariant as UiSkeletonVariant,
} from "@agent/ui";

export type SkeletonVariant = "text" | "rect" | "circle" | UiSkeletonVariant;

export interface SkeletonProps extends Omit<UiSkeletonProps, "variant"> {
  readonly variant?: SkeletonVariant;
  readonly animated?: boolean;
  readonly label?: string;
}

/** Accessible skeleton placeholder backed by @agent/ui. */
export function Skeleton({
  variant = "rect",
  label,
  animated: _animated,
  ...rest
}: SkeletonProps) {
  const mappedVariant: UiSkeletonVariant =
    variant === "rect" ? "rectangular" : variant === "circle" ? "circular" : variant;

  return (
    <UiSkeleton
      variant={mappedVariant}
      role={label ? "status" : undefined}
      aria-label={label}
      {...rest}
    />
  );
}
