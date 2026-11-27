"use client";

import { useRef, type KeyboardEvent, type MouseEvent } from "react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export type SliderValue = number | [number, number];

export interface SliderProps {
  value?: SliderValue;
  defaultValue?: SliderValue;
  onChange?: (value: SliderValue) => void;
  min?: number;
  max?: number;
  step?: number;
  label?: string;
  showValue?: boolean;
  disabled?: boolean;
  id?: string;
  className?: string;
  "aria-label"?: string;
}

function clamp(val: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, val));
}

function snapToStep(val: number, min: number, step: number): number {
  const steps = Math.round((val - min) / step);
  return Number((min + steps * step).toFixed(6));
}

/**
 * Accessible single-thumb or two-thumb range slider with keyboard arrow controls.
 */
export function Slider({
  value,
  defaultValue = 50,
  onChange,
  min = 0,
  max = 100,
  step = 1,
  label,
  showValue = true,
  disabled = false,
  id,
  className,
  "aria-label": ariaLabel,
}: SliderProps) {
  const sliderId = useStableId("slider", id);
  const labelId = `${sliderId}-label`;
  const trackRef = useRef<HTMLDivElement>(null);

  const [current, setCurrent] = useControllable<SliderValue>({
    value,
    defaultValue,
    onChange,
  });

  const isRange = Array.isArray(current);
  const thumbs: number[] = isRange ? [current[0], current[1]] : [current];

  const updateThumb = (thumbIndex: number, rawNext: number) => {
    if (disabled) return;
    const snapped = snapToStep(rawNext, min, step);

    if (!isRange) {
      setCurrent(clamp(snapped, min, max));
      return;
    }

    const low = current[0];
    const high = current[1];
    if (thumbIndex === 0) {
      setCurrent([clamp(snapped, min, high), high]);
    } else {
      setCurrent([low, clamp(snapped, low, max)]);
    }
  };

  const handleThumbKeyDown = (thumbIndex: number, event: KeyboardEvent<HTMLDivElement>) => {
    if (disabled) return;
    const val = thumbs[thumbIndex] ?? min;
    const largeStep = step * 10;
    let next: number | null = null;

    if (event.key === "ArrowRight" || event.key === "ArrowUp") {
      next = val + step;
    } else if (event.key === "ArrowLeft" || event.key === "ArrowDown") {
      next = val - step;
    } else if (event.key === "PageUp") {
      next = val + largeStep;
    } else if (event.key === "PageDown") {
      next = val - largeStep;
    } else if (event.key === "Home") {
      next = isRange && thumbIndex === 1 ? (thumbs[0] ?? min) : min;
    } else if (event.key === "End") {
      next = isRange && thumbIndex === 0 ? (thumbs[1] ?? max) : max;
    }

    if (next !== null) {
      event.preventDefault();
      updateThumb(thumbIndex, next);
    }
  };

  const handleTrackClick = (event: MouseEvent<HTMLDivElement>) => {
    if (disabled || !trackRef.current) return;
    const rect = trackRef.current.getBoundingClientRect();
    if (rect.width <= 0) return;
    const ratio = clamp((event.clientX - rect.left) / rect.width, 0, 1);
    const targetValue = min + ratio * (max - min);

    if (!isRange) {
      updateThumb(0, targetValue);
      return;
    }
    const dist0 = Math.abs(targetValue - (thumbs[0] ?? min));
    const dist1 = Math.abs(targetValue - (thumbs[1] ?? max));
    updateThumb(dist0 <= dist1 ? 0 : 1, targetValue);
  };

  const span = max - min || 1;
  const pct = (val: number) => clamp(((val - min) / span) * 100, 0, 100);
  const fillLeft = isRange ? pct(thumbs[0] ?? min) : 0;
  const fillRight = isRange ? pct(thumbs[1] ?? max) : pct(thumbs[0] ?? min);

  return (
    <div className={cn("flex flex-col gap-2", className)}>
      {label || showValue ? (
        <div className="flex items-center justify-between gap-2 text-sm">
          {label ? (
            <span id={labelId} className="font-medium text-text">
              {label}
            </span>
          ) : (
            <span />
          )}
          {showValue ? (
            <span className="tabular-nums text-text-muted">
              {isRange ? `${thumbs[0]} – ${thumbs[1]}` : `${thumbs[0]}`}
            </span>
          ) : null}
        </div>
      ) : null}

      <div
        ref={trackRef}
        onClick={handleTrackClick}
        className={cn(
          "relative flex h-6 cursor-pointer items-center select-none",
          disabled && "cursor-not-allowed opacity-50",
        )}
      >
        <div className="h-2 w-full rounded-full bg-border" />
        <div
          className="absolute h-2 rounded-full bg-primary"
          style={{ left: `${fillLeft}%`, width: `${Math.max(0, fillRight - fillLeft)}%` }}
        />
        {thumbs.map((val, idx) => {
          const thumbMin = isRange && idx === 1 ? (thumbs[0] ?? min) : min;
          const thumbMax = isRange && idx === 0 ? (thumbs[1] ?? max) : max;
          const thumbAriaLabel = isRange
            ? `${label ?? ariaLabel ?? "Slider"} ${idx === 0 ? "minimum" : "maximum"}`
            : !label
              ? (ariaLabel ?? "Slider")
              : undefined;

          return (
            <div
              key={idx}
              role="slider"
              tabIndex={disabled ? -1 : 0}
              aria-valuemin={thumbMin}
              aria-valuemax={thumbMax}
              aria-valuenow={val}
              aria-disabled={disabled || undefined}
              aria-labelledby={!thumbAriaLabel && label ? labelId : undefined}
              aria-label={thumbAriaLabel}
              onKeyDown={(e) => handleThumbKeyDown(idx, e)}
              style={{ left: `${pct(val)}%` }}
              className={cn(
                "absolute h-4 w-4 -translate-x-1/2 rounded-full border-2 border-primary bg-surface-elevated shadow",
                "transition-transform duration-fast hover:scale-110",
                focusRingClass,
              )}
            />
          );
        })}
      </div>
    </div>
  );
}
