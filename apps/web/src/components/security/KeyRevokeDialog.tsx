"use client";

import React, { useState } from "react";

interface KeyRevokeDialogProps {
  readonly open: boolean;
  readonly orgName: string;
  readonly onConfirm: () => Promise<void> | void;
  readonly onCancel: () => void;
}

const REQUIRED_PHRASE = "REVOKE AND CRYPTO-SHRED";

/** Multi-step typed confirmation dialog for irreversible BYOK key revocation. */
export function KeyRevokeDialog({
  open,
  orgName,
  onConfirm,
  onCancel,
}: KeyRevokeDialogProps) {
  const [step, setStep] = useState<1 | 2>(1);
  const [ackChecked, setAckChecked] = useState(false);
  const [typedPhrase, setTypedPhrase] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  const canAdvance = ackChecked;
  const canConfirm = ackChecked && typedPhrase.trim() === REQUIRED_PHRASE;

  const handleConfirm = async () => {
    if (!canConfirm) return;
    setSubmitting(true);
    try {
      await onConfirm();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Revoke organization encryption key"
      className="space-y-4 rounded-lg border border-danger/50 bg-surface p-5"
    >
      <h2 className="text-base font-semibold text-danger">
        Crypto-Shred & Revoke Key ({orgName})
      </h2>
      <p className="text-xs text-text-muted">
        Revoking this customer-managed key permanently renders encrypted organization
        data unreadable (crypto-shredding). Multi-approver quorum is required.
      </p>

      {step === 1 ? (
        <div className="space-y-3">
          <label className="flex items-center gap-2 text-sm text-text">
            <input
              type="checkbox"
              checked={ackChecked}
              onChange={(e) => setAckChecked(e.target.checked)}
            />
            <span>I understand that all encrypted data will be permanently unreadable.</span>
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={!canAdvance}
              onClick={() => setStep(2)}
              className="rounded bg-danger px-3 py-1.5 text-sm font-medium text-white disabled:opacity-40"
            >
              Continue to Final Confirmation
            </button>
            <button
              type="button"
              onClick={onCancel}
              className="rounded border border-border px-3 py-1.5 text-sm text-text"
            >
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          <label className="block space-y-1 text-xs text-text-muted">
            <span>Type <strong>{REQUIRED_PHRASE}</strong> to confirm:</span>
            <input
              type="text"
              aria-label="Confirmation phrase"
              value={typedPhrase}
              onChange={(e) => setTypedPhrase(e.target.value)}
              className="w-full rounded border border-border bg-bg px-3 py-1.5 text-sm text-text"
            />
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={!canConfirm || submitting}
              onClick={() => void handleConfirm()}
              className="rounded bg-danger px-3 py-1.5 text-sm font-medium text-white disabled:opacity-40"
            >
              {submitting ? "Submitting..." : "Confirm Key Revocation"}
            </button>
            <button
              type="button"
              onClick={onCancel}
              className="rounded border border-border px-3 py-1.5 text-sm text-text"
            >
              Cancel
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
