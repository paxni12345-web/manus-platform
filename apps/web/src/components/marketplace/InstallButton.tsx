"use client";

import React, { useId, useState } from "react";
import { PermissionDisclosure } from "./PermissionDisclosure";

export interface InstallButtonProps {
  readonly listingId: string;
  readonly permissions: readonly string[];
  readonly onInstall: (listingId: string) => Promise<void> | void;
  readonly installed?: boolean;
}

/** Install action requiring explicit user confirmation of requested permissions. */
export function InstallButton({
  listingId,
  permissions,
  onInstall,
  installed = false,
}: InstallButtonProps) {
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const checkboxId = useId();

  const handleInstall = async () => {
    if (!confirmed || installed || submitting) return;
    setSubmitting(true);
    try {
      await onInstall(listingId);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-3 rounded-lg border border-border bg-surface p-4">
      <PermissionDisclosure permissions={permissions} />
      <label htmlFor={checkboxId} className="flex items-center gap-2 text-xs text-text">
        <input
          id={checkboxId}
          type="checkbox"
          checked={confirmed}
          onChange={(e) => setConfirmed(e.target.checked)}
        />
        <span>I have reviewed these permissions and confirm installation.</span>
      </label>
      <button
        type="button"
        disabled={!confirmed || installed || submitting}
        onClick={() => void handleInstall()}
        className="w-full rounded bg-accent px-4 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
      >
        {installed ? "Installed" : submitting ? "Installing..." : "Confirm & Install"}
      </button>
    </div>
  );
}
