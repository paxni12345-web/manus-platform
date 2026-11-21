/**
 * Single memory item row displaying content, category, timestamp, and edit/delete actions.
 *
 * Purpose: Render an individual user memory entry with accessible action buttons.
 */

"use client";

import { Pencil, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/Button";
import type { MemoryItem } from "@/hooks/use-memory";
import type { Locale } from "@/i18n/config";

export interface MemoryItemRowProps {
  readonly item: MemoryItem;
  readonly onEdit: (item: MemoryItem) => void;
  readonly onDelete: (item: MemoryItem) => void;
  readonly locale?: Locale;
}

/** Row displaying a saved user memory with edit and forget actions. */
export function MemoryItemRow({
  item,
  onEdit,
  onDelete,
  locale = "th",
}: MemoryItemRowProps) {
  const isTh = locale === "th";
  const formattedDate = new Date(item.updated_at || item.created_at).toLocaleDateString(
    isTh ? "th-TH" : "en-US",
    { year: "numeric", month: "short", day: "numeric" },
  );

  return (
    <div
      data-testid={`memory-row-${item.id}`}
      className="flex flex-col justify-between gap-3 rounded-lg border border-border bg-surface p-4 sm:flex-row sm:items-start"
    >
      <div className="min-w-0 flex-1 space-y-1.5">
        <p className="whitespace-pre-wrap break-words text-sm text-text">{item.content}</p>
        <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
          {item.category && (
            <span className="rounded-full bg-surface-elevated px-2 py-0.5 font-medium text-text">
              {item.category}
            </span>
          )}
          {item.source_task_id && (
            <span>
              {isTh ? "จากงาน:" : "Task:"} {item.source_task_id}
            </span>
          )}
          <span>{formattedDate}</span>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-1.5">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onEdit(item)}
          leftIcon={<Pencil className="h-3.5 w-3.5" />}
          aria-label={isTh ? "แก้ไขความจำ" : "Edit memory"}
        >
          {isTh ? "แก้ไข" : "Edit"}
        </Button>
        <Button
          variant="ghost"
          size="sm"
          onClick={() => onDelete(item)}
          leftIcon={<Trash2 className="h-3.5 w-3.5 text-danger" />}
          aria-label={isTh ? "ลบความจำ" : "Delete memory"}
        >
          {isTh ? "ลบ" : "Delete"}
        </Button>
      </div>
    </div>
  );
}
