"use client";

import { forwardRef, type ButtonHTMLAttributes } from "react";
import { mergeAriaIds, useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export type SwitchSize = "sm" | "md";

export interface SwitchProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, "onChange" | "value" | "defaultValue"> {
  checked?: boolean;
  defaultChecked?: boolean;
  onChange?: (checked: boolean) => void;
  label?: string;
  description?: string;
  size?: SwitchSize;
}

const trackSizes: Record<SwitchSize, string> = {
  sm: "h-5 w-9",
  md: "h-6 w-11",
};

const thumbSizes: Record<SwitchSize, { base: string; checked: string; unchecked: string }> = {
  sm: { base: "h-4 w-4", checked: "translate-x-4", unchecked: "translate-x-0.5" },
  md: { base: "h-5 w-5", checked: "translate-x-5", unchecked: "translate-x-0.5" },
};

/**
 * Accessible toggle switch implementing `role="switch"` and `aria-checked`.
 */
export const Switch = forwardRef<HTMLButtonElement, SwitchProps>(function Switch(
  {
    checked,
    defaultChecked = false,
    onChange,
    label,
    description,
    size = "md",
    disabled = false,
    id,
    className,
    "aria-label": ariaLabel,
    "aria-describedby": ariaDescribedBy,
    ...rest
  },
  ref,
) {
  const switchId = useStableId("switch", id);
  const labelId = `${switchId}-label`;
  const descId = `${switchId}-desc`;

  const [isChecked, setIsChecked] = useControllable<boolean>({
    value: checked,
    defaultValue: defaultChecked,
    onChange,
  });

  const thumb = thumbSizes[size];

  return (
    <div className={cn("inline-flex items-start gap-3", className)}>
      <button
        ref={ref}
        id={switchId}
        type="button"
        role="switch"
        aria-checked={isChecked}
        aria-labelledby={label ? labelId : undefined}
        aria-label={!label ? (ariaLabel ?? "Toggle") : ariaLabel}
        aria-describedby={mergeAriaIds(description ? descId : undefined, ariaDescribedBy)}
        disabled={disabled}
        onClick={() => setIsChecked(!isChecked)}
        className={cn(
          "relative inline-flex shrink-0 cursor-pointer items-center rounded-full border border-transparent transition-colors duration-fast",
          "disabled:cursor-not-allowed disabled:opacity-50",
          isChecked ? "bg-primary" : "bg-border",
          trackSizes[size],
          focusRingClass,
        )}
        {...rest}
      >
        <span
          aria-hidden="true"
          className={cn(
            "pointer-events-none inline-block rounded-full bg-surface-elevated shadow transition-transform duration-fast",
            thumb.base,
            isChecked ? thumb.checked : thumb.unchecked,
          )}
        />
      </button>
      {label || description ? (
        <div className="flex flex-col">
          {label ? (
            <label
              id={labelId}
              htmlFor={switchId}
              className={cn(
                "cursor-pointer text-sm font-medium leading-6 text-text",
                disabled && "cursor-not-allowed opacity-50",
              )}
            >
              {label}
            </label>
          ) : null}
          {description ? (
            <span id={descId} className="text-xs leading-5 text-text-muted">
              {description}
            </span>
          ) : null}
        </div>
      ) : null}
    </div>
  );
});
