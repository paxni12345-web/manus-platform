"use client";

import { useEffect, useRef, type InputHTMLAttributes, type ReactNode } from "react";
import { Check, Minus } from "lucide-react";
import { mergeAriaIds, useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface CheckboxProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "checked" | "defaultChecked" | "onChange"> {
  checked?: boolean;
  defaultChecked?: boolean;
  indeterminate?: boolean;
  onCheckedChange?: (checked: boolean) => void;
  onChange?: (event: React.ChangeEvent<HTMLInputElement>) => void;
  label?: ReactNode;
  description?: ReactNode;
  error?: ReactNode;
}

/**
 * Accessible 3-state checkbox (unchecked, checked, indeterminate).
 */
export function Checkbox({
  checked,
  defaultChecked = false,
  indeterminate = false,
  onCheckedChange,
  onChange,
  label,
  description,
  error,
  disabled = false,
  id,
  className,
  ...rest
}: CheckboxProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const inputId = useStableId("checkbox", id);
  const descId = description ? `${inputId}-desc` : undefined;
  const errId = error ? `${inputId}-err` : undefined;

  const [isChecked, setIsChecked] = useControllable({
    value: checked,
    defaultValue: defaultChecked,
    onChange: onCheckedChange,
  });

  useEffect(() => {
    if (inputRef.current) {
      inputRef.current.indeterminate = indeterminate;
    }
  }, [indeterminate]);

  const handleChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setIsChecked(event.target.checked);
    onChange?.(event);
  };

  return (
    <div className={cn("inline-flex flex-col gap-1 font-sans", className)}>
      <label
        htmlFor={inputId}
        className={cn(
          "inline-flex items-start gap-2.5 select-none",
          disabled ? "cursor-not-allowed opacity-50" : "cursor-pointer",
        )}
      >
        <span className="relative inline-flex h-5 w-5 shrink-0 items-center justify-center mt-0.5">
          <input
            ref={inputRef}
            id={inputId}
            type="checkbox"
            checked={isChecked}
            aria-checked={indeterminate ? "mixed" : isChecked}
            aria-invalid={error ? true : undefined}
            aria-describedby={mergeAriaIds(descId, errId)}
            disabled={disabled}
            onChange={handleChange}
            className={cn(
              "peer h-5 w-5 appearance-none rounded-sm border border-border bg-bg transition-colors",
              "checked:border-primary checked:bg-primary",
              indeterminate && "border-primary bg-primary",
              error && "border-danger",
              focusRingClass,
            )}
            {...rest}
          />
          <span
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 flex items-center justify-center text-primary-foreground"
          >
            {indeterminate ? (
              <Minus className="h-3.5 w-3.5 stroke-[2.5]" />
            ) : isChecked ? (
              <Check className="h-3.5 w-3.5 stroke-[2.5]" />
            ) : null}
          </span>
        </span>
        {(label || description) && (
          <span className="flex flex-col">
            {label && <span className="text-sm font-medium text-text leading-5">{label}</span>}
            {description && (
              <span id={descId} className="text-xs text-text-muted leading-4">
                {description}
              </span>
            )}
          </span>
        )}
      </label>
      {error && (
        <span id={errId} role="alert" className="text-xs text-danger pl-7">
          {error}
        </span>
      )}
    </div>
  );
}
