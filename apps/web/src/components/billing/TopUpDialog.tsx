/**
 * Modal dialog for purchasing additional credits via Stripe Checkout.
 *
 * Purpose: Let users choose a credit pack or custom amount and redirect to Stripe Checkout.
 * Constraints: Zero `any`, accessible Dialog primitive, <= 120 LOC.
 */

"use client";

import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";

export interface TopUpDialogProps {
  readonly open: boolean;
  readonly onClose: () => void;
  readonly onConfirm: (credits: string) => Promise<void> | void;
  readonly loading?: boolean;
}

const PRESET_PACKS = ["500", "2000", "5000", "10000"] as const;

/** Credit top-up selection modal triggering Stripe Checkout. */
export function TopUpDialog({
  open,
  onClose,
  onConfirm,
  loading = false,
}: TopUpDialogProps) {
  const [selectedCredits, setSelectedCredits] = useState<string>("2000");

  const handleConfirm = async () => {
    await onConfirm(selectedCredits);
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Top Up Credits"
      description="Select a credit pack to purchase via Stripe Checkout."
      footer={
        <div className="flex justify-end gap-2">
          <Button variant="secondary" size="sm" onClick={onClose} disabled={loading}>
            Cancel
          </Button>
          <Button
            variant="primary"
            size="sm"
            loading={loading}
            onClick={() => void handleConfirm()}
          >
            Continue to Checkout
          </Button>
        </div>
      }
    >
      <div className="space-y-4">
        <div className="grid grid-cols-2 gap-2">
          {PRESET_PACKS.map((pack) => {
            const active = selectedCredits === pack;
            return (
              <button
                key={pack}
                type="button"
                onClick={() => setSelectedCredits(pack)}
                className={
                  active
                    ? "rounded-lg border-2 border-primary bg-primary/10 px-3 py-2 text-sm font-semibold text-text"
                    : "rounded-lg border border-border bg-surface px-3 py-2 text-sm font-medium text-text-muted hover:border-primary/50"
                }
              >
                {pack} credits
              </button>
            );
          })}
        </div>

        <label className="block text-xs text-text-muted">
          Custom credits
          <input
            type="number"
            min={100}
            step={100}
            value={selectedCredits}
            onChange={(e) => setSelectedCredits(e.target.value)}
            className="mt-1 w-full rounded-md border border-border bg-surface px-3 py-1.5 font-mono text-sm text-text"
          />
        </label>
      </div>
    </Dialog>
  );
}
