/**
 * Accessible Tabs primitive implementing WAI-ARIA tablist keyboard navigation.
 *
 * Purpose: Support both declarative composition (TabsList/TabsTrigger/TabsContent) and items-prop usage.
 * Constraints: Zero `any`, Arrow/Home/End keyboard navigation, < 200 LOC.
 */

"use client";

import { Tabs as UiTabs } from "@agent/ui";
import { clsx } from "clsx";
import { createContext, useContext, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { twMerge } from "tailwind-merge";

export interface TabItem {
  readonly value: string;
  readonly label: ReactNode;
  readonly content: ReactNode;
  readonly disabled?: boolean;
}

interface TabsContextValue {
  readonly activeValue: string;
  readonly baseId: string;
  readonly orientation: "horizontal" | "vertical";
  readonly selectTab: (value: string) => void;
}

const TabsContext = createContext<TabsContextValue | null>(null);

function useTabsContext(): TabsContextValue {
  const ctx = useContext(TabsContext);
  if (!ctx) throw new Error("Tabs compound components must be rendered inside <Tabs>");
  return ctx;
}

export interface TabsProps {
  readonly value?: string;
  readonly defaultValue?: string;
  readonly onValueChange?: (value: string) => void;
  readonly orientation?: "horizontal" | "vertical";
  readonly items?: readonly TabItem[];
  readonly label?: string;
  readonly className?: string;
  readonly children?: ReactNode;
}

/** Root Tabs container supporting controlled and uncontrolled active tab state. */
export function Tabs({
  value, defaultValue = "", onValueChange, orientation = "horizontal", items, label, className, children,
}: TabsProps) {
  const [uncontrolled, setUncontrolled] = useState(value ?? (defaultValue || items?.[0]?.value || ""));
  const activeValue = value !== undefined ? value : uncontrolled;
  const baseId = useId();
  const selectTab = (next: string): void => {
    if (value === undefined) setUncontrolled(next);
    onValueChange?.(next);
  };

  if (items && items.length > 0 && !children) {
    return (
      <UiTabs
        items={items.map((item) => ({
          id: item.value,
          label: item.label,
          content: item.content,
          disabled: item.disabled,
        }))}
        value={value}
        defaultValue={defaultValue}
        onValueChange={onValueChange}
        orientation={orientation}
        className={className}
      />
    );
  }

  return (
    <TabsContext.Provider value={{ activeValue, baseId, orientation, selectTab }}>
      <div className={twMerge(clsx("flex flex-col", className))}>
        {items ? (
          <>
            <TabsList aria-label={label}>
              {items.map((item) => (
                <TabsTrigger key={item.value} value={item.value} disabled={item.disabled}>{item.label}</TabsTrigger>
              ))}
            </TabsList>
            {items.map((item) => (
              <TabsContent key={item.value} value={item.value}>{item.content}</TabsContent>
            ))}
          </>
        ) : children}
      </div>
    </TabsContext.Provider>
  );
}

export interface TabsListProps {
  readonly "aria-label"?: string;
  readonly className?: string;
  readonly children: ReactNode;
}

/** Accessible tablist handling Arrow, Home, and End keyboard navigation. */
export function TabsList({ "aria-label": ariaLabel, className, children }: TabsListProps) {
  const { orientation } = useTabsContext();
  const listRef = useRef<HTMLDivElement>(null);

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>): void => {
    const container = listRef.current;
    if (!container) return;
    const tabs = Array.from(container.querySelectorAll<HTMLButtonElement>('[role="tab"]:not([disabled])'));
    const currentIdx = tabs.indexOf(document.activeElement as HTMLButtonElement);
    if (tabs.length === 0 || currentIdx === -1) return;

    const nextKey = orientation === "vertical" ? "ArrowDown" : "ArrowRight";
    const prevKey = orientation === "vertical" ? "ArrowUp" : "ArrowLeft";
    let targetIdx: number | null = null;
    if (event.key === nextKey) targetIdx = (currentIdx + 1) % tabs.length;
    else if (event.key === prevKey) targetIdx = (currentIdx - 1 + tabs.length) % tabs.length;
    else if (event.key === "Home") targetIdx = 0;
    else if (event.key === "End") targetIdx = tabs.length - 1;

    if (targetIdx !== null) {
      event.preventDefault();
      tabs[targetIdx]?.focus();
      tabs[targetIdx]?.click();
    }
  };

  return (
    <div
      ref={listRef}
      role="tablist"
      aria-label={ariaLabel}
      aria-orientation={orientation}
      tabIndex={-1}
      onKeyDown={handleKeyDown}
      className={twMerge(
        clsx(
          "inline-flex items-center gap-1 rounded-lg border border-border bg-surface-elevated p-1",
          orientation === "vertical" && "flex-col items-stretch",
          className,
        ),
      )}
    >
      {children}
    </div>
  );
}

export interface TabsTriggerProps {
  readonly value: string;
  readonly disabled?: boolean;
  readonly className?: string;
  readonly children: ReactNode;
}

/** Individual tab trigger button synchronized with its TabsContent panel. */
export function TabsTrigger({ value, disabled = false, className, children }: TabsTriggerProps) {
  const { activeValue, baseId, selectTab } = useTabsContext();
  const isSelected = activeValue === value;

  return (
    <button
      type="button"
      role="tab"
      id={`${baseId}-tab-${value}`}
      aria-selected={isSelected}
      aria-controls={`${baseId}-panel-${value}`}
      tabIndex={isSelected ? 0 : -1}
      disabled={disabled}
      onClick={() => selectTab(value)}
      className={twMerge(
        clsx(
          "inline-flex items-center justify-center rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:pointer-events-none disabled:opacity-50",
          isSelected ? "bg-surface text-text shadow-sm" : "text-text-muted hover:text-text",
          className,
        ),
      )}
    >
      {children}
    </button>
  );
}

export interface TabsContentProps {
  readonly value: string;
  readonly className?: string;
  readonly children: ReactNode;
}

/** Accessible tabpanel displayed when its matching tab value is active. */
export function TabsContent({ value, className, children }: TabsContentProps) {
  const { activeValue, baseId } = useTabsContext();
  if (activeValue !== value) return null;

  return (
    <div
      role="tabpanel"
      id={`${baseId}-panel-${value}`}
      aria-labelledby={`${baseId}-tab-${value}`}
      tabIndex={0}
      className={twMerge(clsx("mt-3 focus:outline-none", className))}
    >
      {children}
    </div>
  );
}
