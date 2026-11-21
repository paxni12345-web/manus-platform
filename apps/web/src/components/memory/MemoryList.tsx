/**
 * List of user memory items with loading and empty states.
 *
 * Purpose: Render MemoryItemRow entries or an empty/loading placeholder.
 */

"use client";

import type { MemoryItem } from "@/hooks/use-memory";
import type { Locale } from "@/i18n/config";

import { MemoryItemRow } from "./MemoryItemRow";

export interface MemoryListProps {
  readonly items: readonly MemoryItem[];
  readonly isLoading?: boolean;
  readonly onEdit: (item: MemoryItem) => void;
  readonly onDelete: (item: MemoryItem) => void;
  readonly locale?: Locale;
}

/** Displays a list of memories, loading skeleton, or empty state message. */
export function MemoryList({
  items,
  isLoading = false,
  onEdit,
  onDelete,
  locale = "th",
}: MemoryListProps) {
  const isTh = locale === "th";

  if (isLoading) {
    return (
      <div className="space-y-3" aria-busy="true" aria-label={isTh ? "กำลังโหลด" : "Loading"}>
        {[1, 2, 3].map((idx) => (
          <div
            key={idx}
            className="h-20 animate-pulse rounded-lg border border-border bg-surface-elevated"
          />
        ))}
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-border bg-surface p-8 text-center">
        <p className="text-sm text-text-muted">
          {isTh ? "ยังไม่มีความจำที่บันทึกไว้" : "No memories saved yet."}
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {items.map((item) => (
        <MemoryItemRow
          key={item.id}
          item={item}
          onEdit={onEdit}
          onDelete={onDelete}
          locale={locale}
        />
      ))}
    </div>
  );
}
