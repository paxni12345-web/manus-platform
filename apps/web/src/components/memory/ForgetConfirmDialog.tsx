/**
 * Confirmation dialog for deleting one memory or forgetting all memories.
 *
 * Purpose: Prevent accidental bulk deletion by requiring the user to type "DELETE" when mode="all".
 */

"use client";

import { useEffect, useId, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import type { Locale } from "@/i18n/config";

export interface ForgetConfirmDialogProps {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly mode: "single" | "all";
  readonly itemLabel?: string;
  readonly onConfirm: () => Promise<void> | void;
  readonly locale?: Locale;
}

/** Confirmation modal requiring typed "DELETE" confirmation for bulk memory wipe. */
export function ForgetConfirmDialog({
  open,
  onOpenChange,
  mode,
  itemLabel,
  onConfirm,
  locale = "th",
}: ForgetConfirmDialogProps) {
  const isTh = locale === "th";
  const inputId = useId();
  const [confirmText, setConfirmText] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (open) {
      setConfirmText("");
      setSubmitting(false);
    }
  }, [open]);

  const requiresDeleteWord = mode === "all";
  const canConfirm = !requiresDeleteWord || confirmText.trim() === "DELETE";

  const handleConfirm = async () => {
    if (!canConfirm || submitting) return;
    setSubmitting(true);
    try {
      await onConfirm();
      onOpenChange(false);
    } finally {
      setSubmitting(false);
    }
  };

  const title =
    mode === "all"
      ? isTh
        ? "ลบความจำทั้งหมด"
        : "Forget all memories"
      : isTh
        ? "ลบความจำนี้"
        : "Delete memory";

  const description =
    mode === "all"
      ? isTh
        ? "การดำเนินการนี้ไม่สามารถย้อนกลับได้ ความจำทั้งหมดจะถูกลบถาวร"
        : "This action cannot be undone. All saved memories will be permanently deleted."
      : itemLabel
        ? isTh
          ? `ต้องการลบ "${itemLabel}" ใช่หรือไม่?`
          : `Are you sure you want to delete "${itemLabel}"?`
        : isTh
          ? "ต้องการลบความจำนี้ใช่หรือไม่?"
          : "Are you sure you want to delete this memory?";

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={title}
      description={description}
      closeLabel={isTh ? "ปิด" : "Close"}
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={submitting}>
            {isTh ? "ยกเลิก" : "Cancel"}
          </Button>
          <Button
            variant="danger"
            onClick={handleConfirm}
            disabled={!canConfirm}
            loading={submitting}
          >
            {mode === "all" ? (isTh ? "ลบทั้งหมด" : "Forget All") : isTh ? "ลบ" : "Delete"}
          </Button>
        </>
      }
    >
      {requiresDeleteWord && (
        <div className="space-y-1.5">
          <label htmlFor={inputId} className="block text-sm font-medium text-text">
            {isTh ? "พิมพ์ DELETE เพื่อยืนยัน" : "Type DELETE to confirm"}
          </label>
          <input
            id={inputId}
            type="text"
            value={confirmText}
            onChange={(e) => setConfirmText(e.target.value)}
            placeholder="DELETE"
            autoComplete="off"
            className="w-full rounded-md border border-border bg-surface px-3 py-2 text-sm text-text focus:border-danger focus:outline-none focus:ring-1 focus:ring-danger"
          />
        </div>
      )}
    </Dialog>
  );
}
