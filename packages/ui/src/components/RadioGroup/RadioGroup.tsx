"use client";

import {
  createContext,
  useCallback,
  useContext,
  useRef,
  type HTMLAttributes,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface RadioOption {
  value: string;
  label: ReactNode;
  description?: ReactNode;
  disabled?: boolean;
}

export interface RadioGroupProps extends Omit<HTMLAttributes<HTMLDivElement>, "onChange"> {
  /** Controlled selected value. */
  value?: string;
  /** Initial selected value for uncontrolled usage. */
  defaultValue?: string;
  /** Called when the selected value changes. */
  onValueChange?: (value: string) => void;
  /** Optional visible group label. */
  label?: string;
  /** Layout direction for radio items. */
  orientation?: "vertical" | "horizontal";
  /** Declarative list of radio options (alternative to composing `RadioGroupItem`). */
  options?: RadioOption[];
  /** Disable all items in the group. */
  disabled?: boolean;
  /** Name attribute for form submission. */
  name?: string;
}

interface RadioGroupContextValue {
  value: string;
  onSelect: (value: string) => void;
  disabled: boolean;
  registerItem: (value: string, el: HTMLButtonElement | null, itemDisabled: boolean) => void;
  onItemKeyDown: (event: KeyboardEvent<HTMLButtonElement>, value: string) => void;
  focusableValue: string | undefined;
}

const RadioGroupContext = createContext<RadioGroupContextValue | null>(null);

export interface RadioGroupItemProps extends Omit<HTMLAttributes<HTMLButtonElement>, "onSelect"> {
  value: string;
  label: ReactNode;
  description?: ReactNode;
  disabled?: boolean;
}

/**
 * Single choice radio group with roving tabindex and arrow-key navigation.
 */
export function RadioGroup({
  value,
  defaultValue = "",
  onValueChange,
  label,
  orientation = "vertical",
  options,
  disabled = false,
  name,
  className,
  children,
  "aria-label": ariaLabel,
  "aria-labelledby": ariaLabelledBy,
  ...rest
}: RadioGroupProps) {
  const labelId = useStableId("radiogroup-label");
  const [selected, setSelected] = useControllable<string>({
    value,
    defaultValue,
    onChange: onValueChange,
  });

  const itemsRef = useRef<Array<{ value: string; el: HTMLButtonElement; disabled: boolean }>>([]);

  const registerItem = useCallback(
    (itemValue: string, el: HTMLButtonElement | null, itemDisabled: boolean) => {
      itemsRef.current = itemsRef.current.filter((entry) => entry.value !== itemValue);
      if (el) {
        itemsRef.current.push({ value: itemValue, el, disabled: itemDisabled });
      }
    },
    [],
  );

  const onSelect = useCallback(
    (nextValue: string) => {
      if (disabled) return;
      setSelected(nextValue);
    },
    [disabled, setSelected],
  );

  const onItemKeyDown = useCallback(
    (event: KeyboardEvent<HTMLButtonElement>, currentValue: string) => {
      if (disabled) return;
      const enabled = itemsRef.current.filter((entry) => !entry.disabled);
      if (enabled.length === 0) return;

      const idx = enabled.findIndex((entry) => entry.value === currentValue);
      if (idx === -1) return;

      let nextIndex: number | null = null;
      if (event.key === "ArrowDown" || event.key === "ArrowRight") {
        nextIndex = (idx + 1) % enabled.length;
      } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
        nextIndex = (idx - 1 + enabled.length) % enabled.length;
      } else if (event.key === "Home") {
        nextIndex = 0;
      } else if (event.key === "End") {
        nextIndex = enabled.length - 1;
      }

      if (nextIndex !== null) {
        event.preventDefault();
        const target = enabled[nextIndex];
        if (target) {
          target.el.focus();
          setSelected(target.value);
        }
      }
    },
    [disabled, setSelected],
  );

  const firstEnabledOption = options?.find((opt) => !opt.disabled)?.value;
  const focusableValue = selected || firstEnabledOption;

  const computedLabelledBy = label ? labelId : ariaLabelledBy;
  const computedAriaLabel = !computedLabelledBy ? (ariaLabel ?? "Radio group") : ariaLabel;

  return (
    <RadioGroupContext.Provider
      value={{
        value: selected,
        onSelect,
        disabled,
        registerItem,
        onItemKeyDown,
        focusableValue,
      }}
    >
      <div className={cn("space-y-2", className)}>
        {label ? (
          <div id={labelId} className="text-sm font-medium text-text">
            {label}
          </div>
        ) : null}
        <div
          role="radiogroup"
          aria-orientation={orientation}
          aria-labelledby={computedLabelledBy}
          aria-label={computedAriaLabel}
          className={cn(
            "flex gap-2",
            orientation === "vertical" ? "flex-col" : "flex-row flex-wrap",
          )}
          {...rest}
        >
          {options
            ? options.map((opt) => (
                <RadioGroupItem
                  key={opt.value}
                  value={opt.value}
                  label={opt.label}
                  description={opt.description}
                  disabled={opt.disabled}
                />
              ))
            : children}
        </div>
        {name ? <input type="hidden" name={name} value={selected} /> : null}
      </div>
    </RadioGroupContext.Provider>
  );
}

/**
 * Individual radio option button inside a `RadioGroup`.
 */
export function RadioGroupItem({
  value,
  label,
  description,
  disabled: itemDisabled = false,
  className,
  ...rest
}: RadioGroupItemProps) {
  const ctx = useContext(RadioGroupContext);
  if (!ctx) {
    throw new Error("RadioGroupItem must be used inside RadioGroup");
  }

  const isDisabled = ctx.disabled || itemDisabled;
  const checked = ctx.value === value;
  const isTabStop = checked || ctx.focusableValue === value || (!ctx.focusableValue && !isDisabled);

  return (
    <button
      ref={(el) => ctx.registerItem(value, el, isDisabled)}
      type="button"
      role="radio"
      aria-checked={checked}
      disabled={isDisabled}
      tabIndex={isDisabled ? -1 : isTabStop ? 0 : -1}
      onClick={() => !isDisabled && ctx.onSelect(value)}
      onKeyDown={(e) => ctx.onItemKeyDown(e, value)}
      className={cn(
        "flex items-start gap-2.5 rounded-lg border border-border bg-surface-elevated px-3 py-2 text-left transition-colors duration-fast",
        "hover:bg-surface disabled:cursor-not-allowed disabled:opacity-50",
        checked && "border-primary bg-primary/5",
        focusRingClass,
        className,
      )}
      {...rest}
    >
      <span
        aria-hidden="true"
        className={cn(
          "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition-colors",
          checked ? "border-primary bg-primary" : "border-border bg-bg",
        )}
      >
        {checked ? <span className="h-1.5 w-1.5 rounded-full bg-primary-foreground" /> : null}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block break-words text-sm font-medium text-text">{label}</span>
        {description ? (
          <span className="mt-0.5 block break-words text-xs text-text-muted">{description}</span>
        ) : null}
      </span>
    </button>
  );
}
