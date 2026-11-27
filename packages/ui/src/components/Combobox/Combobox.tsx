"use client";

import {
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type CompositionEvent,
  type KeyboardEvent,
} from "react";
import { ChevronDown, Loader2 } from "lucide-react";
import { useStableId } from "../../utils/a11y";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface ComboboxOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface ComboboxProps {
  options?: ComboboxOption[];
  loadOptions?: (query: string) => Promise<ComboboxOption[]>;
  value?: string | null;
  defaultValue?: string | null;
  onChange?: (value: string, option: ComboboxOption) => void;
  label?: string;
  placeholder?: string;
  emptyText?: string;
  loadingText?: string;
  disabled?: boolean;
  id?: string;
  className?: string;
}

/**
 * Searchable combobox supporting async options and Thai IME composition safety.
 */
export function Combobox({
  options = [],
  loadOptions,
  value,
  defaultValue = null,
  onChange,
  label,
  placeholder = "Search...",
  emptyText = "No results found",
  loadingText = "Loading...",
  disabled = false,
  id,
  className,
}: ComboboxProps) {
  const inputId = useStableId("combobox", id);
  const listboxId = `${inputId}-listbox`;
  const containerRef = useRef<HTMLDivElement>(null);
  const isComposingRef = useRef(false);
  const requestSeqRef = useRef(0);

  const [selectedValue, setSelectedValue] = useControllable<string | null>({
    value,
    defaultValue,
  });

  const [asyncOptions, setAsyncOptions] = useState<ComboboxOption[]>(options);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);

  const initialLabel =
    options.find((o) => o.value === selectedValue)?.label ?? "";
  const [query, setQuery] = useState(initialLabel);

  useEffect(() => {
    if (!loadOptions) {
      setAsyncOptions(options);
    }
  }, [options, loadOptions]);

  useEffect(() => {
    if (!open) return;
    const handleOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, [open]);

  const triggerSearch = async (nextQuery: string) => {
    if (!loadOptions) return;
    const seq = ++requestSeqRef.current;
    setLoading(true);
    try {
      const results = await loadOptions(nextQuery);
      if (seq === requestSeqRef.current) {
        setAsyncOptions(results);
        setActiveIndex(0);
      }
    } finally {
      if (seq === requestSeqRef.current) {
        setLoading(false);
      }
    }
  };

  const displayedOptions = loadOptions
    ? asyncOptions
    : options.filter((opt) =>
        opt.label.toLowerCase().includes(query.trim().toLowerCase()),
      );

  const selectOption = (opt: ComboboxOption) => {
    if (opt.disabled) return;
    setSelectedValue(opt.value);
    setQuery(opt.label);
    setOpen(false);
    onChange?.(opt.value, opt);
  };

  const handleChange = (event: ChangeEvent<HTMLInputElement>) => {
    const next = event.target.value;
    setQuery(next);
    setOpen(true);
    setActiveIndex(0);
    const nativeComposing = (event.nativeEvent as InputEvent).isComposing;
    if (!isComposingRef.current && !nativeComposing) {
      void triggerSearch(next);
    }
  };

  const handleCompositionStart = () => {
    isComposingRef.current = true;
  };

  const handleCompositionEnd = (event: CompositionEvent<HTMLInputElement>) => {
    isComposingRef.current = false;
    void triggerSearch(event.currentTarget.value);
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.nativeEvent.isComposing || isComposingRef.current || event.key === "Process") {
      return;
    }

    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (!open) {
        setOpen(true);
        return;
      }
      setActiveIndex((prev) =>
        displayedOptions.length > 0 ? (prev + 1) % displayedOptions.length : 0,
      );
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) {
        setOpen(true);
        return;
      }
      setActiveIndex((prev) =>
        displayedOptions.length > 0
          ? (prev - 1 + displayedOptions.length) % displayedOptions.length
          : 0,
      );
    } else if (event.key === "Enter" && open) {
      const opt = displayedOptions[activeIndex];
      if (opt && !opt.disabled) {
        event.preventDefault();
        selectOption(opt);
      }
    } else if (event.key === "Escape" && open) {
      event.preventDefault();
      setOpen(false);
    }
  };

  const activeOption = open ? displayedOptions[activeIndex] : undefined;
  const activeDescendantId = activeOption ? `${listboxId}-opt-${activeIndex}` : undefined;

  return (
    <div ref={containerRef} className={cn("relative flex flex-col gap-1 font-sans w-72", className)}>
      {label && (
        <label htmlFor={inputId} className="text-sm font-medium text-text">
          {label}
        </label>
      )}
      <div className="relative flex items-center">
        <input
          id={inputId}
          type="text"
          role="combobox"
          aria-expanded={open}
          aria-controls={listboxId}
          aria-autocomplete="list"
          aria-activedescendant={activeDescendantId}
          value={query}
          placeholder={placeholder}
          disabled={disabled}
          onFocus={() => {
            setOpen(true);
            if (loadOptions && asyncOptions.length === 0) {
              void triggerSearch(query);
            }
          }}
          onChange={handleChange}
          onCompositionStart={handleCompositionStart}
          onCompositionEnd={handleCompositionEnd}
          onKeyDown={handleKeyDown}
          className={cn(
            "w-full rounded-md border border-border bg-bg px-3 py-2 pr-8 text-sm text-text placeholder:text-text-muted",
            disabled && "opacity-50 cursor-not-allowed",
            focusRingClass,
          )}
        />
        <span aria-hidden="true" className="pointer-events-none absolute right-2.5 text-text-muted">
          {loading ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <ChevronDown className="h-4 w-4" />
          )}
        </span>
      </div>

      {open && (
        <ul
          id={listboxId}
          role="listbox"
          aria-label={label ?? placeholder}
          className="absolute top-full left-0 z-50 mt-1 max-h-60 w-full overflow-auto rounded-md border border-border bg-surface-elevated p-1 shadow-popover"
        >
          {loading ? (
            <li className="px-3 py-2 text-sm text-text-muted">{loadingText}</li>
          ) : displayedOptions.length === 0 ? (
            <li className="px-3 py-2 text-sm text-text-muted">{emptyText}</li>
          ) : (
            displayedOptions.map((opt, idx) => {
              const isSelected = opt.value === selectedValue;
              const isActive = idx === activeIndex;
              return (
                <li
                  key={opt.value}
                  id={`${listboxId}-opt-${idx}`}
                  role="option"
                  aria-selected={isSelected}
                  aria-disabled={opt.disabled || undefined}
                  onMouseDown={(e) => {
                    e.preventDefault();
                    selectOption(opt);
                  }}
                  className={cn(
                    "cursor-pointer rounded-sm px-3 py-1.5 text-sm text-text",
                    isActive && "bg-surface",
                    isSelected && "font-semibold text-primary",
                    opt.disabled && "opacity-40 cursor-not-allowed",
                  )}
                >
                  {opt.label}
                </li>
              );
            })
          )}
        </ul>
      )}
    </div>
  );
}
