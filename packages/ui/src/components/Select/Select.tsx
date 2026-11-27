"use client";

import { Check, ChevronDown } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps {
  options: SelectOption[];
  value?: string;
  defaultValue?: string;
  onChange?: (value: string) => void;
  label?: string;
  placeholder?: string;
  disabled?: boolean;
  id?: string;
  className?: string;
  "aria-label"?: string;
}

/**
 * Accessible custom select listbox with keyboard navigation and typeahead search.
 */
export function Select({
  options,
  value,
  defaultValue = "",
  onChange,
  label,
  placeholder = "Select an option",
  disabled = false,
  id,
  className,
  "aria-label": ariaLabel,
}: SelectProps) {
  const selectId = useStableId("select", id);
  const labelId = `${selectId}-label`;
  const listboxId = `${selectId}-listbox`;

  const [selectedValue, setSelectedValue] = useControllable<string>({
    value,
    defaultValue,
    onChange,
  });

  const [isOpen, setIsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState<number>(() => {
    const idx = options.findIndex((o) => o.value === selectedValue && !o.disabled);
    return idx >= 0 ? idx : options.findIndex((o) => !o.disabled);
  });

  const containerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const typeaheadRef = useRef<{ query: string; timer: ReturnType<typeof setTimeout> | null }>({
    query: "",
    timer: null,
  });

  const selectedOption = options.find((o) => o.value === selectedValue);

  useEffect(() => {
    if (!isOpen) return;
    const handleOutsideClick = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, [isOpen]);

  const findNextEnabled = (start: number, delta: 1 | -1): number => {
    if (options.length === 0) return -1;
    let idx = start;
    for (let i = 0; i < options.length; i += 1) {
      idx = (idx + delta + options.length) % options.length;
      if (!options[idx]?.disabled) return idx;
    }
    return -1;
  };

  const findBoundaryEnabled = (fromEnd: boolean): number => {
    const indices = options.map((_, i) => i);
    const ordered = fromEnd ? indices.reverse() : indices;
    return ordered.find((i) => !options[i]?.disabled) ?? -1;
  };

  const selectAt = (index: number) => {
    const opt = options[index];
    if (!opt || opt.disabled) return;
    setSelectedValue(opt.value);
    setIsOpen(false);
    triggerRef.current?.focus();
  };

  const handleTypeahead = (char: string) => {
    if (typeaheadRef.current.timer) clearTimeout(typeaheadRef.current.timer);
    typeaheadRef.current.query += char.toLowerCase();
    typeaheadRef.current.timer = setTimeout(() => {
      typeaheadRef.current.query = "";
    }, 500);

    const q = typeaheadRef.current.query;
    const matchIdx = options.findIndex(
      (o) => !o.disabled && o.label.toLowerCase().startsWith(q),
    );
    if (matchIdx >= 0) {
      setActiveIndex(matchIdx);
      if (!isOpen) setSelectedValue(options[matchIdx]!.value);
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (disabled) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
        const idx = options.findIndex((o) => o.value === selectedValue && !o.disabled);
        setActiveIndex(idx >= 0 ? idx : findBoundaryEnabled(false));
      } else {
        setActiveIndex((prev) => findNextEnabled(prev, 1));
      }
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
        setActiveIndex(findBoundaryEnabled(true));
      } else {
        setActiveIndex((prev) => findNextEnabled(prev, -1));
      }
    } else if (event.key === "Home" && isOpen) {
      event.preventDefault();
      setActiveIndex(findBoundaryEnabled(false));
    } else if (event.key === "End" && isOpen) {
      event.preventDefault();
      setActiveIndex(findBoundaryEnabled(true));
    } else if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (!isOpen) {
        setIsOpen(true);
      } else if (activeIndex >= 0) {
        selectAt(activeIndex);
      }
    } else if (event.key === "Escape" && isOpen) {
      event.preventDefault();
      setIsOpen(false);
    } else if (event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
      handleTypeahead(event.key);
    }
  };

  const activeOptionId = isOpen && activeIndex >= 0 ? `${selectId}-opt-${activeIndex}` : undefined;

  return (
    <div ref={containerRef} className={cn("relative flex flex-col gap-1.5", className)}>
      {label ? (
        <label id={labelId} htmlFor={selectId} className="text-sm font-medium text-text">
          {label}
        </label>
      ) : null}
      <button
        ref={triggerRef}
        id={selectId}
        type="button"
        role="combobox"
        disabled={disabled}
        aria-expanded={isOpen}
        aria-haspopup="listbox"
        aria-controls={listboxId}
        aria-activedescendant={activeOptionId}
        aria-labelledby={label ? labelId : undefined}
        aria-label={!label ? (ariaLabel ?? placeholder) : ariaLabel}
        onClick={() => !disabled && setIsOpen((prev) => !prev)}
        onKeyDown={handleKeyDown}
        className={cn(
          "flex h-10 w-full items-center justify-between gap-2 rounded-md border border-border bg-surface-elevated px-3 text-left text-sm text-text",
          "transition-colors duration-fast disabled:cursor-not-allowed disabled:opacity-50",
          focusRingClass,
        )}
      >
        <span className={cn("truncate", !selectedOption && "text-text-muted")}>
          {selectedOption ? selectedOption.label : placeholder}
        </span>
        <ChevronDown
          aria-hidden="true"
          className={cn("h-4 w-4 shrink-0 text-text-muted transition-transform", isOpen && "rotate-180")}
        />
      </button>

      {isOpen ? (
        <ul
          id={listboxId}
          role="listbox"
          aria-labelledby={label ? labelId : undefined}
          aria-label={!label ? (ariaLabel ?? placeholder) : undefined}
          className="absolute top-full z-50 mt-1 max-h-60 w-full overflow-auto rounded-md border border-border bg-surface-elevated p-1 shadow-popover"
        >
          {options.map((opt, idx) => {
            const isSelected = opt.value === selectedValue;
            const isActive = idx === activeIndex;
            return (
              <li
                key={opt.value}
                id={`${selectId}-opt-${idx}`}
                role="option"
                aria-selected={isSelected}
                aria-disabled={opt.disabled || undefined}
                onMouseEnter={() => !opt.disabled && setActiveIndex(idx)}
                onClick={() => selectAt(idx)}
                className={cn(
                  "flex cursor-pointer items-center justify-between rounded-sm px-2.5 py-1.5 text-sm",
                  isActive && "bg-surface text-text",
                  isSelected && "font-medium text-primary",
                  opt.disabled && "cursor-not-allowed opacity-40",
                )}
              >
                <span className="truncate">{opt.label}</span>
                {isSelected ? <Check aria-hidden="true" className="h-4 w-4 shrink-0" /> : null}
              </li>
            );
          })}
        </ul>
      ) : null}
    </div>
  );
}
