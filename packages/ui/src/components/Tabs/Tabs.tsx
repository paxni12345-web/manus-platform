"use client";

import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { cn } from "../../utils/cn";
import { useStableId } from "../../utils/a11y";
import { focusRingClass } from "../../utils/focus";
import { useControllable } from "../../utils/use-controllable";

export interface TabItem {
  id: string;
  label: ReactNode;
  content: ReactNode;
  disabled?: boolean;
}

export type TabsOrientation = "horizontal" | "vertical";

export interface TabsProps {
  items: TabItem[];
  value?: string;
  defaultValue?: string;
  onValueChange?: (id: string) => void;
  orientation?: TabsOrientation;
  ariaLabel?: string;
  className?: string;
}

export function Tabs({
  items,
  value,
  defaultValue,
  onValueChange,
  orientation = "horizontal",
  ariaLabel = "Tabs",
  className,
}: TabsProps) {
  const baseId = useStableId("tabs");
  const firstEnabled = items.find((item) => !item.disabled)?.id ?? "";
  const [activeId, setActiveId] = useControllable<string>({
    value,
    defaultValue: defaultValue ?? firstEnabled,
    onChange: onValueChange,
  });

  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  const enabledItems = items.filter((item) => !item.disabled);

  const selectByIndex = (nextIdx: number) => {
    const target = enabledItems[nextIdx];
    if (!target) return;
    setActiveId(target.id);
    tabRefs.current[target.id]?.focus();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>, currentId: string) => {
    if (enabledItems.length === 0) return;
    const currentIndex = enabledItems.findIndex((item) => item.id === currentId);
    if (currentIndex === -1) return;

    const prevKey = orientation === "horizontal" ? "ArrowLeft" : "ArrowUp";
    const nextKey = orientation === "horizontal" ? "ArrowRight" : "ArrowDown";

    if (event.key === nextKey) {
      event.preventDefault();
      selectByIndex((currentIndex + 1) % enabledItems.length);
    } else if (event.key === prevKey) {
      event.preventDefault();
      selectByIndex((currentIndex - 1 + enabledItems.length) % enabledItems.length);
    } else if (event.key === "Home") {
      event.preventDefault();
      selectByIndex(0);
    } else if (event.key === "End") {
      event.preventDefault();
      selectByIndex(enabledItems.length - 1);
    }
  };

  const isVertical = orientation === "vertical";

  return (
    <div className={cn("flex", isVertical ? "flex-row gap-4" : "flex-col gap-3", className)}>
      <div
        role="tablist"
        aria-label={ariaLabel}
        aria-orientation={orientation}
        className={cn(
          "flex border-border",
          isVertical ? "flex-col border-r pr-2 gap-1" : "flex-row border-b gap-1",
        )}
      >
        {items.map((item) => {
          const isSelected = item.id === activeId;
          const tabId = `${baseId}-tab-${item.id}`;
          const panelId = `${baseId}-panel-${item.id}`;

          return (
            <button
              key={item.id}
              ref={(el) => {
                tabRefs.current[item.id] = el;
              }}
              id={tabId}
              type="button"
              role="tab"
              aria-selected={isSelected}
              aria-controls={panelId}
              disabled={item.disabled}
              tabIndex={isSelected ? 0 : -1}
              onClick={() => !item.disabled && setActiveId(item.id)}
              onKeyDown={(e) => handleKeyDown(e, item.id)}
              className={cn(
                "px-3 py-2 text-sm font-medium transition-colors whitespace-nowrap rounded-t-md",
                "disabled:opacity-50 disabled:pointer-events-none",
                focusRingClass,
                isSelected
                  ? "text-primary border-b-2 border-primary bg-surface-elevated/50"
                  : "text-text-muted hover:text-text hover:bg-surface-elevated/40",
              )}
            >
              {item.label}
            </button>
          );
        })}
      </div>

      {items.map((item) => {
        const isSelected = item.id === activeId;
        const tabId = `${baseId}-tab-${item.id}`;
        const panelId = `${baseId}-panel-${item.id}`;

        return (
          <div
            key={item.id}
            id={panelId}
            role="tabpanel"
            aria-labelledby={tabId}
            hidden={!isSelected}
            tabIndex={0}
            className={cn("rounded-md p-2 text-sm text-text", focusRingClass)}
          >
            {isSelected ? item.content : null}
          </div>
        );
      })}
    </div>
  );
}
