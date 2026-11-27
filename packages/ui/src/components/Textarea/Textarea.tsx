"use client";

import {
  forwardRef,
  useCallback,
  useEffect,
  useRef,
  type TextareaHTMLAttributes,
} from "react";
import { countGraphemes } from "../../tokens/typography";
import { mergeAriaIds, useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface TextareaProps
  extends Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "value" | "defaultValue" | "onChange"> {
  value?: string;
  defaultValue?: string;
  onChange?: (value: string) => void;
  label?: string;
  description?: string;
  error?: string;
  maxGraphemes?: number;
  showCount?: boolean;
  autoGrow?: boolean;
  minRows?: number;
  containerClassName?: string;
}

/**
 * Accessible auto-growing textarea with Thai-safe grapheme character counter.
 */
export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  {
    value,
    defaultValue = "",
    onChange,
    label,
    description,
    error,
    maxGraphemes,
    showCount = true,
    autoGrow = true,
    minRows = 3,
    disabled = false,
    required = false,
    id,
    className,
    containerClassName,
    "aria-label": ariaLabel,
    "aria-describedby": ariaDescribedBy,
    ...rest
  },
  forwardedRef,
) {
  const textareaId = useStableId("textarea", id);
  const descId = `${textareaId}-desc`;
  const errorId = `${textareaId}-error`;
  const countId = `${textareaId}-count`;
  const internalRef = useRef<HTMLTextAreaElement | null>(null);

  const [currentValue, setCurrentValue] = useControllable<string>({
    value,
    defaultValue,
    onChange,
  });

  const setRefs = useCallback(
    (node: HTMLTextAreaElement | null) => {
      internalRef.current = node;
      if (typeof forwardedRef === "function") {
        forwardedRef(node);
      } else if (forwardedRef) {
        forwardedRef.current = node;
      }
    },
    [forwardedRef],
  );

  useEffect(() => {
    const el = internalRef.current;
    if (!autoGrow || !el) return;
    el.style.height = "auto";
    if (el.scrollHeight > 0) {
      el.style.height = `${el.scrollHeight}px`;
    }
  }, [autoGrow, currentValue]);

  const graphemeCount = countGraphemes(currentValue);
  const isOverLimit = maxGraphemes !== undefined && graphemeCount > maxGraphemes;
  const isInvalid = Boolean(error) || isOverLimit;

  return (
    <div className={cn("flex flex-col gap-1.5", containerClassName)}>
      {label ? (
        <label htmlFor={textareaId} className="text-sm font-medium text-text">
          {label}
          {required ? <span className="ml-0.5 text-danger">*</span> : null}
        </label>
      ) : null}
      <textarea
        ref={setRefs}
        id={textareaId}
        rows={minRows}
        value={currentValue}
        disabled={disabled}
        required={required}
        aria-label={!label ? (ariaLabel ?? "Text input") : ariaLabel}
        aria-invalid={isInvalid || undefined}
        aria-describedby={mergeAriaIds(
          description ? descId : undefined,
          error ? errorId : undefined,
          showCount ? countId : undefined,
          ariaDescribedBy,
        )}
        onChange={(e) => setCurrentValue(e.target.value)}
        className={cn(
          "w-full rounded-md border bg-surface-elevated px-3 py-2 text-sm leading-relaxed text-text placeholder:text-text-muted",
          "transition-colors duration-fast",
          autoGrow ? "resize-none overflow-hidden" : "resize-y",
          isInvalid ? "border-danger" : "border-border",
          "disabled:cursor-not-allowed disabled:opacity-50",
          focusRingClass,
          className,
        )}
        {...rest}
      />
      <div className="flex items-start justify-between gap-2 text-xs">
        <div className="flex flex-col gap-0.5">
          {error ? (
            <span id={errorId} role="alert" className="text-danger">
              {error}
            </span>
          ) : description ? (
            <span id={descId} className="text-text-muted">
              {description}
            </span>
          ) : null}
        </div>
        {showCount ? (
          <span
            id={countId}
            data-testid="textarea-counter"
            className={cn(
              "ml-auto shrink-0 tabular-nums",
              isOverLimit ? "font-medium text-danger" : "text-text-muted",
            )}
          >
            {maxGraphemes !== undefined ? `${graphemeCount} / ${maxGraphemes}` : `${graphemeCount}`}
          </span>
        ) : null}
      </div>
    </div>
  );
});
