import { Loader2 } from "lucide-react";
import type { HTMLAttributes } from "react";
import { cn } from "../../utils/cn";

export type SpinnerSize = "sm" | "md" | "lg";
export type SpinnerTone = "primary" | "muted" | "inherit";

export interface SpinnerProps extends HTMLAttributes<HTMLDivElement> {
  size?: SpinnerSize;
  tone?: SpinnerTone;
  label?: string;
  showLabel?: boolean;
}

const sizeClasses: Record<SpinnerSize, string> = {
  sm: "h-4 w-4",
  md: "h-6 w-6",
  lg: "h-8 w-8",
};

const toneClasses: Record<SpinnerTone, string> = {
  primary: "text-primary",
  muted: "text-text-muted",
  inherit: "text-current",
};

/**
 * Accessible loading indicator with `role="status"` and `aria-busy="true"`.
 */
export function Spinner({
  size = "md",
  tone = "primary",
  label = "Loading...",
  showLabel = false,
  className,
  ...rest
}: SpinnerProps) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-live="polite"
      className={cn("inline-flex items-center gap-2", className)}
      {...rest}
    >
      <Loader2
        aria-hidden="true"
        className={cn(
          "animate-spin motion-reduce:animate-none",
          sizeClasses[size],
          toneClasses[tone],
        )}
      />
      <span className={showLabel ? "text-sm text-text-muted" : "sr-only"}>{label}</span>
    </div>
  );
}
