/**
 * GDPR/privacy data export and account deletion panel with re-authentication confirmation.
 *
 * Purpose: Let users request a data export or initiate account deletion gated behind re-auth.
 */

"use client";

import { Download, ShieldAlert, Trash2 } from "lucide-react";
import { useId, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";

export interface DataRequestPanelProps {
  readonly onExport: () => Promise<unknown>;
  readonly onDeleteAccount: (reauthPassword: string) => Promise<unknown>;
}

/** Panel for requesting personal data export and re-auth-gated account deletion. */
export function DataRequestPanel({ onExport, onDeleteAccount }: DataRequestPanelProps) {
  const [exporting, setExporting] = useState(false);
  const [exportStatus, setExportStatus] = useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [reauthPassword, setReauthPassword] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteStatus, setDeleteStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const passwordId = useId();

  const handleExport = async () => {
    setExporting(true);
    setExportStatus(null);
    setDeleteStatus(null);
    setError(null);
    try {
      await onExport();
      setExportStatus("Data export requested. You will be notified when it is ready.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to request data export.");
    } finally {
      setExporting(false);
    }
  };

  const handleConfirmDelete = async () => {
    const trimmed = reauthPassword.trim();
    if (!trimmed) {
      setError("Re-authentication password is required to delete your account.");
      return;
    }
    setDeleting(true);
    setDeleteStatus(null);
    setError(null);
    try {
      await onDeleteAccount(trimmed);
      setDeleteOpen(false);
      setReauthPassword("");
      setDeleteStatus("Account deletion requested. Pending verification.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Account deletion failed.");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="space-y-4">
      {exportStatus && (
        <div
          role="status"
          className="rounded-md border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300"
        >
          {exportStatus}
        </div>
      )}

      {deleteStatus && (
        <div
          role="status"
          className="rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-700 dark:text-amber-300"
        >
          {deleteStatus}
        </div>
      )}

      {error && !deleteOpen && (
        <div role="alert" className="rounded-md border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-border bg-surface p-5">
        <div>
          <h3 className="text-sm font-semibold text-text">Export personal data</h3>
          <p className="text-xs text-text-muted">
            Download a machine-readable archive of your tasks, settings, and profile data.
          </p>
        </div>
        <Button
          variant="outline"
          loading={exporting}
          leftIcon={<Download className="h-4 w-4" />}
          onClick={() => void handleExport()}
        >
          Request export
        </Button>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-danger/30 bg-surface p-5">
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden="true" />
          <div>
            <h3 className="text-sm font-semibold text-text">Delete account</h3>
            <p className="text-xs text-text-muted">
              Permanently erase your account and associated workspace data. Requires re-authentication.
            </p>
          </div>
        </div>
        <Button
          variant="danger"
          leftIcon={<Trash2 className="h-4 w-4" />}
          onClick={() => {
            setError(null);
            setDeleteOpen(true);
          }}
        >
          Delete account
        </Button>
      </div>

      <Dialog
        open={deleteOpen}
        onOpenChange={(open) => {
          setDeleteOpen(open);
          if (!open) {
            setReauthPassword("");
            setError(null);
          }
        }}
        title="Confirm account deletion"
        description="Please re-authenticate with your password to permanently delete your account."
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setDeleteOpen(false)} disabled={deleting}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={deleting}
              onClick={() => void handleConfirmDelete()}
            >
              Confirm deletion
            </Button>
          </div>
        }
      >
        <div className="space-y-3">
          <label htmlFor={passwordId} className="block text-sm font-medium text-text">
            Re-authentication password
          </label>
          <input
            id={passwordId}
            type="password"
            value={reauthPassword}
            onChange={(e) => setReauthPassword(e.target.value)}
            placeholder="Enter your password"
            className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          />
          {error && (
            <p role="alert" className="text-sm text-danger">
              {error}
            </p>
          )}
        </div>
      </Dialog>
    </div>
  );
}
