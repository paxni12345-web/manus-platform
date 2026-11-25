/**
 * Consent toggle component with clear privacy explanation and disable confirmation.
 */

"use client";

import { useState } from "react";
import { ShieldCheck, ShieldOff } from "lucide-react";

import { Button } from "@/components/ui/Button";

export interface ConsentToggleProps {
  readonly enabled: boolean;
  readonly onToggle: (nextEnabled: boolean) => void;
}

/** Opt-in/opt-out switch for self-learning with explicit deletion confirmation. */
export function ConsentToggle({ enabled, onToggle }: ConsentToggleProps) {
  const [confirmingDisable, setConfirmingDisable] = useState(false);

  const handleClick = () => {
    if (enabled) {
      setConfirmingDisable(true);
    } else {
      onToggle(true);
    }
  };

  const handleConfirmDisable = () => {
    setConfirmingDisable(false);
    onToggle(false);
  };

  return (
    <section
      aria-label="Self-learning consent"
      className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-5"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-2.5">
          {enabled ? (
            <ShieldCheck className="mt-0.5 h-5 w-5 text-emerald-500" aria-hidden="true" />
          ) : (
            <ShieldOff className="mt-0.5 h-5 w-5 text-text-muted" aria-hidden="true" />
          )}
          <div>
            <h2 className="text-sm font-semibold text-text">
              Self-Learning Pipeline ({enabled ? "Enabled" : "Disabled"})
            </h2>
            <p className="text-xs text-text-muted">
              Disabled by default. When enabled, only verifier-passed runs without PII or
              legal hold are used to propose skills, playbooks, and lessons for your approval.
            </p>
          </div>
        </div>

        <Button
          size="sm"
          variant={enabled ? "ghost" : "primary"}
          onClick={handleClick}
        >
          {enabled ? "Disable Learning" : "Enable Learning"}
        </Button>
      </div>

      {confirmingDisable && (
        <div
          role="alertdialog"
          aria-label="Confirm disabling self-learning"
          className="flex flex-col gap-2 rounded border border-border bg-surface-muted p-3"
        >
          <p className="text-xs text-text">
            Disabling learning immediately stops trace collection, cancels pending
            proposals, and deletes unapproved draft artifacts.
          </p>
          <div className="flex gap-2">
            <Button size="sm" variant="primary" onClick={handleConfirmDisable}>
              Confirm Disable
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => setConfirmingDisable(false)}
            >
              Keep Enabled
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}
