/**
 * Notification channel and event preference matrix.
 *
 * Purpose: Let users toggle in-app, email digest, task completion, and task failure alerts.
 */

"use client";

import { useId, useState } from "react";

import type {
  NotificationPreferences,
  UpdateNotificationPreferencesInput,
} from "@/hooks/use-notifications";

interface PreferenceRow {
  readonly key: keyof NotificationPreferences;
  readonly label: string;
  readonly description: string;
}

const PREFERENCE_ROWS: readonly PreferenceRow[] = [
  {
    key: "in_app",
    label: "In-app notifications",
    description: "Show real-time alerts in the notification bell.",
  },
  {
    key: "email_digest",
    label: "Email digest",
    description: "Receive a daily summary of task activity by email.",
  },
  {
    key: "task_completed",
    label: "Task completed",
    description: "Notify when an agent task finishes successfully.",
  },
  {
    key: "task_failed",
    label: "Task failed",
    description: "Notify immediately when a task encounters an error.",
  },
];

export interface PreferenceMatrixProps {
  readonly preferences: NotificationPreferences | null;
  readonly loading?: boolean;
  readonly onUpdate: (input: UpdateNotificationPreferencesInput) => Promise<unknown>;
}

/** Toggle matrix for notification delivery channels and event types. */
export function PreferenceMatrix({
  preferences,
  loading = false,
  onUpdate,
}: PreferenceMatrixProps) {
  const [updatingKey, setUpdatingKey] = useState<keyof NotificationPreferences | null>(null);
  const [error, setError] = useState<string | null>(null);
  const idPrefix = useId();

  if (loading || !preferences) {
    return (
      <div
        aria-busy={loading || undefined}
        className="rounded-lg border border-border bg-surface p-6 text-sm text-text-muted"
      >
        {loading ? "Loading notification preferences..." : "Preferences unavailable."}
      </div>
    );
  }

  const handleToggle = async (key: keyof NotificationPreferences, nextValue: boolean) => {
    setUpdatingKey(key);
    setError(null);
    try {
      await onUpdate({ [key]: nextValue });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update preference.");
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

      {PREFERENCE_ROWS.map((row) => {
        const inputId = `${idPrefix}-${row.key}`;
        return (
          <div
            key={row.key}
            className="flex items-center justify-between gap-4 rounded-md border border-border p-3"
          >
            <label htmlFor={inputId} className="cursor-pointer">
              <span className="block text-sm font-medium text-text">{row.label}</span>
              <span className="block text-xs text-text-muted">{row.description}</span>
            </label>
            <input
              id={inputId}
              type="checkbox"
              checked={preferences[row.key]}
              disabled={updatingKey === row.key}
              onChange={(e) => void handleToggle(row.key, e.target.checked)}
              className="h-4 w-4 accent-primary"
            />
          </div>
        );
      })}
    </div>
  );
}
