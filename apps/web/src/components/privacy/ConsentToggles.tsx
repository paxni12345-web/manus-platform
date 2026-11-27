/**
 * Opt-in privacy consent toggles defaulting all switches to OFF (false).
 *
 * Purpose: Allow users to explicitly opt in to analytics, telemetry, and marketing communications.
 */

"use client";

import { useId, useState } from "react";

import {
  DEFAULT_CONSENTS,
  type ConsentPreferences,
  type UpdateConsentInput,
} from "@/hooks/use-consent";

interface ConsentOption {
  readonly key: "analytics" | "telemetry" | "marketing";
  readonly label: string;
  readonly description: string;
}

const CONSENT_OPTIONS: readonly ConsentOption[] = [
  {
    key: "analytics",
    label: "Product analytics",
    description: "Allow anonymized usage metrics to help improve product workflows.",
  },
  {
    key: "telemetry",
    label: "Diagnostic telemetry",
    description: "Share performance and error diagnostics for faster troubleshooting.",
  },
  {
    key: "marketing",
    label: "Product updates & marketing",
    description: "Receive occasional emails about new features and releases.",
  },
];

export interface ConsentTogglesProps {
  readonly consents?: ConsentPreferences;
  readonly loading?: boolean;
  readonly onUpdate: (input: UpdateConsentInput) => Promise<unknown>;
}

/** Opt-in privacy consent toggle list with all options defaulting to false. */
export function ConsentToggles({
  consents = DEFAULT_CONSENTS,
  loading = false,
  onUpdate,
}: ConsentTogglesProps) {
  const [updatingKey, setUpdatingKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const idPrefix = useId();

  if (loading) {
    return (
      <div
        aria-busy="true"
        className="rounded-lg border border-border bg-surface p-6 text-sm text-text-muted"
      >
        Loading privacy preferences...
      </div>
    );
  }

  const handleChange = async (key: ConsentOption["key"], nextValue: boolean) => {
    setUpdatingKey(key);
    setError(null);
    try {
      await onUpdate({ [key]: nextValue });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update consent.");
    } finally {
      setUpdatingKey(null);
    }
  };

  return (
    <div className="space-y-3 rounded-lg border border-border bg-surface p-6">
      {error && (
        <div role="alert" className="rounded-md border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
          {error}
        </div>
      )}

      {CONSENT_OPTIONS.map((option) => {
        const inputId = `${idPrefix}-${option.key}`;
        return (
          <div
            key={option.key}
            className="flex items-center justify-between gap-4 rounded-md border border-border p-3"
          >
            <label htmlFor={inputId} className="cursor-pointer">
              <span className="block text-sm font-medium text-text">{option.label}</span>
              <span className="block text-xs text-text-muted">{option.description}</span>
            </label>
            <input
              id={inputId}
              type="checkbox"
              checked={Boolean(consents[option.key])}
              disabled={updatingKey === option.key}
              onChange={(e) => void handleChange(option.key, e.target.checked)}
              className="h-4 w-4 accent-primary"
            />
          </div>
        );
      })}
    </div>
  );
}
