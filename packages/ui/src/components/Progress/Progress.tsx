import type { HTMLAttributes } from "react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";

export type ProgressVariant = "bar" | "circular";
export type ProgressSize = "sm" | "md" | "lg";
export type ProgressTone = "primary" | "success" | "warning" | "danger";

export interface ProgressProps extends HTMLAttributes<HTMLDivElement> {
  /** Current progress value. Omit or set `indeterminate` for an indeterminate indicator. */
  value?: number;
  /** Minimum value for the progress range. */
  min?: number;
  /** Maximum value for the progress range. */
  max?: number;
  /** Render as a horizontal bar or circular ring. */
  variant?: ProgressVariant;
  /** Force indeterminate animation even if `value` is provided. */
  indeterminate?: boolean;
  /** Visual size preset. */
  size?: ProgressSize;
  /** Semantic color tone. */
  tone?: ProgressTone;
  /** Optional visible label associated with the progressbar. */
  label?: string;
  /** Show formatted percentage text alongside the indicator. */
  showValue?: boolean;
}

const BAR_HEIGHT: Record<ProgressSize, string> = {
  sm: "h-1.5",
  md: "h-2.5",
  lg: "h-4",
};

const CIRCLE_SIZE: Record<ProgressSize, { px: number; stroke: number; text: string }> = {
  sm: { px: 28, stroke: 3, text: "text-[10px]" },
  md: { px: 44, stroke: 4, text: "text-xs" },
  lg: { px: 64, stroke: 5, text: "text-sm" },
};

const TONE_BAR: Record<ProgressTone, string> = {
  primary: "bg-primary",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
};

const TONE_STROKE: Record<ProgressTone, string> = {
  primary: "stroke-primary",
  success: "stroke-success",
  warning: "stroke-warning",
  danger: "stroke-danger",
};

/**
 * Displays determinate or indeterminate task progress as a bar or circular ring.
 */
export function Progress({
  value,
  min = 0,
  max = 100,
  variant = "bar",
  indeterminate,
  size = "md",
  tone = "primary",
  label,
  showValue = false,
  className,
  "aria-label": ariaLabel,
  "aria-labelledby": ariaLabelledBy,
  ...rest
}: ProgressProps) {
  const labelId = useStableId("progress-label");
  const isIndeterminate = indeterminate ?? value === undefined;
  const safeMax = max > min ? max : min + 100;
  const clamped = isIndeterminate ? undefined : Math.min(safeMax, Math.max(min, value ?? min));
  const percent =
    clamped !== undefined ? Math.round(((clamped - min) / (safeMax - min)) * 100) : 0;

  const computedLabelledBy = label ? labelId : ariaLabelledBy;
  const computedAriaLabel = !computedLabelledBy ? (ariaLabel ?? "Progress") : ariaLabel;

  if (variant === "circular") {
    const { px, stroke, text } = CIRCLE_SIZE[size];
    const radius = (px - stroke) / 2;
    const circumference = 2 * Math.PI * radius;
    const dashOffset = isIndeterminate
      ? circumference * 0.72
      : circumference - (percent / 100) * circumference;

    return (
      <div className={cn("inline-flex flex-col items-center gap-1.5", className)} {...rest}>
        <div
          role="progressbar"
          aria-valuemin={min}
          aria-valuemax={safeMax}
          aria-valuenow={clamped}
          aria-valuetext={isIndeterminate ? "Loading" : `${percent}%`}
          aria-labelledby={computedLabelledBy}
          aria-label={computedAriaLabel}
          className="relative inline-flex items-center justify-center"
          style={{ width: px, height: px }}
        >
          <svg
            width={px}
            height={px}
            viewBox={`0 0 ${px} ${px}`}
            className={cn("-rotate-90", isIndeterminate && "animate-spin")}
            aria-hidden="true"
          >
            <circle
              cx={px / 2}
              cy={px / 2}
              r={radius}
              fill="none"
              strokeWidth={stroke}
              className="stroke-border/60"
            />
            <circle
              cx={px / 2}
              cy={px / 2}
              r={radius}
              fill="none"
              strokeWidth={stroke}
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              className={cn("transition-[stroke-dashoffset] duration-normal", TONE_STROKE[tone])}
            />
          </svg>
          {showValue && !isIndeterminate ? (
            <span className={cn("absolute font-medium text-text", text)}>{percent}%</span>
          ) : null}
        </div>
        {label ? (
          <span id={labelId} className="text-xs font-medium text-text-muted">
            {label}
          </span>
        ) : null}
      </div>
    );
  }

  return (
    <div className={cn("w-full space-y-1.5", className)} {...rest}>
      {label || (showValue && !isIndeterminate) ? (
        <div className="flex items-center justify-between gap-2 text-xs">
          {label ? (
            <span id={labelId} className="font-medium text-text">
              {label}
            </span>
          ) : (
            <span />
          )}
          {showValue && !isIndeterminate ? (
            <span className="font-mono text-text-muted">{percent}%</span>
          ) : null}
        </div>
      ) : null}
      <div
        role="progressbar"
        aria-valuemin={min}
        aria-valuemax={safeMax}
        aria-valuenow={clamped}
        aria-valuetext={isIndeterminate ? "Loading" : `${percent}%`}
        aria-labelledby={computedLabelledBy}
        aria-label={computedAriaLabel}
        className={cn(
          "w-full overflow-hidden rounded-full bg-surface-elevated ring-1 ring-inset ring-border/70",
          BAR_HEIGHT[size],
        )}
      >
        <div
          className={cn(
            "h-full rounded-full transition-[width] duration-normal",
            TONE_BAR[tone],
            isIndeterminate && "w-2/5 animate-pulse",
          )}
          style={isIndeterminate ? undefined : { width: `${percent}%` }}
        />
      </div>
    </div>
  );
}
