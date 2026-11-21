/**
 * Modal dialog for creating or editing a user memory entry.
 *
 * Purpose: Provide validated content and optional category inputs inside Dialog.
 */

"use client";

import { useEffect, useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import type { CreateMemoryInput, MemoryItem } from "@/hooks/use-memory";
import type { Locale } from "@/i18n/config";

export interface MemoryEditorProps {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly initialItem?: MemoryItem | null;
  readonly onSave: (input: CreateMemoryInput) => Promise<void> | void;
  readonly locale?: Locale;
}

/** Accessible dialog for adding or updating a memory item. */
export function MemoryEditor({
  open,
  onOpenChange,
  initialItem = null,
  onSave,
  locale = "th",
}: MemoryEditorProps) {
  const isTh = locale === "th";
  const contentId = useId();
  const categoryId = useId();

  const [content, setContent] = useState("");
  const [category, setCategory] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setContent(initialItem?.content ?? "");
      setCategory(initialItem?.category ?? "");
      setError(null);
      setSaving(false);
    }
  }, [open, initialItem]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = content.trim();
    if (!trimmed) {
      setError(isTh ? "กรุณากรอกเนื้อหาความจำ" : "Memory content is required.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const cat = category.trim();
      await onSave({ content: trimmed, ...(cat ? { category: cat } : {}) });
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : isTh ? "บันทึกไม่สำเร็จ" : "Failed to save.");
    } finally {
      setSaving(false);
    }
  };

  const title = initialItem
    ? isTh
      ? "แก้ไขความจำ"
      : "Edit memory"
    : isTh
      ? "เพิ่มความจำใหม่"
      : "Add memory";

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={title}
      closeLabel={isTh ? "ปิด" : "Close"}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-1.5">
          <label htmlFor={contentId} className="block text-sm font-medium text-text">
            {isTh ? "เนื้อหา" : "Content"}
          </label>
          <textarea
            id={contentId}
            rows={4}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder={isTh ? "เช่น ชอบสรุปแบบ bullet..." : "e.g. Prefers concise bullet summaries..."}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>

        <div className="space-y-1.5">
          <label htmlFor={categoryId} className="block text-sm font-medium text-text">
            {isTh ? "หมวดหมู่ (ไม่บังคับ)" : "Category (optional)"}
          </label>
          <input
            id={categoryId}
            type="text"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            placeholder={isTh ? "เช่น preferences, work" : "e.g. preferences, work"}
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>

        {error && (
          <p role="alert" className="text-xs text-danger">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={saving}>
            {isTh ? "ยกเลิก" : "Cancel"}
          </Button>
          <Button type="submit" loading={saving}>
            {isTh ? "บันทึก" : "Save"}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
