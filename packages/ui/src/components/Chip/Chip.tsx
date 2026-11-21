import type { HTMLAttributes, KeyboardEvent, ReactNode } from "react";
import { X } from "lucide-react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export type ChipVariant = "default" | "outline";

export interface ChipProps extends Omit<HTMLAttributes<HTMLSpanElement>, "onSelect"> {
  children: ReactNode;
  selected?: boolean;
  defaultSelected?: boolean;
  onSelectedChange?: (selected: boolean) => void;
  selectable?: boolean;
  removable?: boolean;
  onRemove?: () => void;
  removeLabel?: string;
  disabled?: boolean;
  variant?: ChipVariant;
  icon?: ReactNode;
}

/**
 * Selectable and/or removable chip supporting Backspace/Delete removal.
 */
export function Chip({
  children,
  selected,
  defaultSelected = false,
  onSelectedChange,
  selectable = false,
  removable = false,
  onRemove,
  removeLabel = "Remove",
  disabled = false,
  variant = "default",
  icon,
  className,
  onKeyDown,
  ...rest
}: ChipProps) {
  const isSelectable =
    selectable || selected !== undefined || onSelectedChange !== undefined;

  const [isSelected, setIsSelected] = useControllable({
    value: selected,
    defaultValue: defaultSelected,
    onChange: onSelectedChange,
  });

  const handleKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (disabled) return;
    if (removable && (event.key === "Backspace" || event.key === "Delete")) {
      event.preventDefault();
      onRemove?.();
    }
    onKeyDown?.(event as KeyboardEvent<HTMLSpanElement>);
  };

  const baseClasses = cn(
    "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium font-sans transition-colors",
    variant === "outline" ? "bg-transparent" : "bg-surface",
    isSelected
      ? "border-primary bg-primary/15 text-primary"
      : "border-border text-text",
    disabled && "opacity-50 cursor-not-allowed",
    className,
  );

  return (
    <span
      className={baseClasses}
      data-selected={isSelectable ? String(isSelected) : undefined}
      onKeyDown={handleKeyDown}
      tabIndex={!isSelectable && removable && !disabled ? 0 : undefined}
      {...rest}
    >
      {icon && (
        <span aria-hidden="true" className="inline-flex items-center shrink-0">
          {icon}
        </span>
      )}
      {isSelectable ? (
        <button
          type="button"
          disabled={disabled}
          aria-pressed={isSelected}
          onClick={() => setIsSelected(!isSelected)}
          className={cn("inline-flex items-center rounded-sm text-left", focusRingClass)}
        >
          {children}
        </button>
      ) : (
        <span>{children}</span>
      )}
      {removable && (
        <button
          type="button"
          disabled={disabled}
          aria-label={removeLabel}
          onClick={() => onRemove?.()}
          className={cn(
            "inline-flex items-center justify-center rounded-full p-0.5 text-text-muted hover:bg-border/40 hover:text-text",
            focusRingClass,
          )}
        >
          <X className="h-3 w-3" aria-hidden="true" />
        </button>
      )}
    </span>
  );
}
