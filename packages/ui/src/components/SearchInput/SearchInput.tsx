"use client";

import { Search, X } from "lucide-react";
import { forwardRef, useEffect, useRef, type InputHTMLAttributes } from "react";
import { mergeAriaIds, useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export type SearchInputSize = "sm" | "md" | "lg";

export interface SearchInputProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, "size" | "value" | "defaultValue" | "onChange"> {
  value?: string;
  defaultValue?: string;
  onChange?: (value: string) => void;
  onDebouncedChange?: (value: string) => void;
  debounceMs?: number;
  onClear?: () => void;
  label?: string;
  clearLabel?: string;
  size?: SearchInputSize;
  containerClassName?: string;
}

const sizeClasses: Record<SearchInputSize, string> = {
  sm: "h-8 pl-8 pr-8 text-xs",
  md: "h-10 pl-9 pr-9 text-sm",
  lg: "h-12 pl-10 pr-10 text-base",
};

const iconSizeClasses: Record<SearchInputSize, string> = {
  sm: "h-3.5 w-3.5 left-2.5",
  md: "h-4 w-4 left-3",
  lg: "h-5 w-5 left-3",
};

/**
 * Accessible search input with debounced change callback and clear button.
 */
export const SearchInput = forwardRef<HTMLInputElement, SearchInputProps>(function SearchInput(
  {
    value,
    defaultValue = "",
    onChange,
    onDebouncedChange,
    debounceMs = 300,
    onClear,
    label,
    clearLabel = "Clear search",
    size = "md",
    disabled = false,
    placeholder = "Search...",
    id,
    className,
    containerClassName,
    "aria-label": ariaLabel,
    "aria-describedby": ariaDescribedBy,
    ...rest
  },
  ref,
) {
  const inputId = useStableId("search", id);
  const labelId = `${inputId}-label`;
  const [currentValue, setCurrentValue] = useControllable<string>({
    value,
    defaultValue,
    onChange,
  });

  const isFirstRender = useRef(true);
  const skipNextDebounce = useRef(false);
  const onDebouncedRef = useRef(onDebouncedChange);
  onDebouncedRef.current = onDebouncedChange;

  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false;
      return;
    }
    if (skipNextDebounce.current) {
      skipNextDebounce.current = false;
      return;
    }
    const timer = setTimeout(() => {
      onDebouncedRef.current?.(currentValue);
    }, debounceMs);
    return () => clearTimeout(timer);
  }, [currentValue, debounceMs]);

  const handleClear = () => {
    skipNextDebounce.current = true;
    setCurrentValue("");
    onDebouncedRef.current?.("");
    onClear?.();
  };

  return (
    <div className={cn("flex flex-col gap-1.5", containerClassName)}>
      {label ? (
        <label id={labelId} htmlFor={inputId} className="text-sm font-medium text-text">
          {label}
        </label>
      ) : null}
      <div className="relative flex items-center">
        <Search
          aria-hidden="true"
          className={cn(
            "pointer-events-none absolute text-text-muted",
            iconSizeClasses[size],
          )}
        />
        <input
          ref={ref}
          id={inputId}
          type="search"
          role="searchbox"
          value={currentValue}
          disabled={disabled}
          placeholder={placeholder}
          aria-label={!label ? (ariaLabel ?? "Search") : ariaLabel}
          aria-describedby={mergeAriaIds(ariaDescribedBy)}
          onChange={(e) => setCurrentValue(e.target.value)}
          className={cn(
            "w-full rounded-md border border-border bg-surface-elevated text-text placeholder:text-text-muted",
            "transition-colors duration-fast",
            "disabled:cursor-not-allowed disabled:opacity-50",
            "[&::-webkit-search-cancel-button]:hidden",
            focusRingClass,
            sizeClasses[size],
            className,
          )}
          {...rest}
        />
        {currentValue.length > 0 && !disabled ? (
          <button
            type="button"
            onClick={handleClear}
            aria-label={clearLabel}
            className={cn(
              "absolute right-2 inline-flex h-6 w-6 items-center justify-center rounded-sm text-text-muted hover:text-text",
              focusRingClass,
            )}
          >
            <X aria-hidden="true" className="h-3.5 w-3.5" />
          </button>
        ) : null}
      </div>
    </div>
  );
});
