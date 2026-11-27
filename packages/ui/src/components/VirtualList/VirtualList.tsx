"use client";

import { useVirtualizer } from "@tanstack/react-virtual";
import { useRef, type ReactNode } from "react";
import { cn } from "../../utils/cn";
import { focusRingClass } from "../../utils/focus";

export interface VirtualListProps<T> {
  items: T[];
  estimateSize: (index: number) => number;
  renderItem: (item: T, index: number) => ReactNode;
  height?: number;
  overscan?: number;
  getItemKey?: (index: number) => string | number;
  ariaLabel?: string;
  className?: string;
}

/**
 * Variable-height virtualized list powered by `@tanstack/react-virtual`.
 */
export function VirtualList<T>({
  items,
  estimateSize,
  renderItem,
  height = 400,
  overscan = 5,
  getItemKey,
  ariaLabel = "Virtualized list",
  className,
}: VirtualListProps<T>) {
  const parentRef = useRef<HTMLDivElement>(null);

  const virtualizer = useVirtualizer({
    count: items.length,
    getScrollElement: () => parentRef.current,
    estimateSize,
    overscan,
    getItemKey,
    initialRect: { width: 400, height },
    ...(typeof ResizeObserver === "undefined"
      ? {
          observeElementRect: (_instance, cb) => {
            cb({ width: 400, height });
            return undefined;
          },
        }
      : {}),
  });

  const virtualItems = virtualizer.getVirtualItems();

  return (
    <div
      ref={parentRef}
      role="list"
      aria-label={ariaLabel}
      tabIndex={0}
      style={{ height: `${height}px` }}
      className={cn(
        "overflow-auto rounded-lg border border-border bg-surface-elevated",
        focusRingClass,
        className,
      )}
    >
      <div
        style={{
          height: `${virtualizer.getTotalSize()}px`,
          width: "100%",
          position: "relative",
        }}
      >
        {virtualItems.map((virtualRow) => {
          const item = items[virtualRow.index];
          if (item === undefined) return null;
          return (
            <div
              key={virtualRow.key}
              role="listitem"
              data-index={virtualRow.index}
              ref={typeof ResizeObserver !== "undefined" ? virtualizer.measureElement : undefined}
              style={{
                position: "absolute",
                top: 0,
                left: 0,
                width: "100%",
                transform: `translateY(${virtualRow.start}px)`,
              }}
            >
              {renderItem(item, virtualRow.index)}
            </div>
          );
        })}
      </div>
    </div>
  );
}
