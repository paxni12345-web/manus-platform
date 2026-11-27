/**
 * Organization security and feature policy editor with 409 optimistic concurrency conflict handling.
 *
 * Purpose: Allow owners/admins to update org policies and display an actionable 409 conflict banner.
 */

"use client";

import { AlertTriangle, RefreshCw, Save } from "lucide-react";
import { useEffect, useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import type { OrgPolicies, UpdateOrgPoliciesInput } from "@/hooks/use-org";
import { isApiClientError } from "@/lib/api-client";
import { hasPermission } from "@/lib/permissions";
import type { OrgRole } from "@/stores/org-store";

export interface PolicyEditorProps {
  readonly policies: OrgPolicies | null;
  readonly actorRole: OrgRole;
  readonly loading?: boolean;
  readonly onSave: (input: UpdateOrgPoliciesInput) => Promise<unknown>;
  readonly onReload?: () => void;
}

function isConflictError(err: unknown): boolean {
  if (isApiClientError(err) && err.status === 409) return true;
  return typeof err === "object" && err !== null && (err as { status?: number }).status === 409;
}

/** Form for editing organization security policies with 409 conflict detection. */
export function PolicyEditor({
  policies,
  actorRole,
  loading = false,
  onSave,
  onReload,
}: PolicyEditorProps) {
  const [allowExternal, setAllowExternal] = useState(policies?.allow_external_connectors ?? false);
  const [allowPublicShare, setAllowPublicShare] = useState(policies?.allow_public_share ?? false);
  const [requireSso, setRequireSso] = useState(policies?.require_sso ?? false);
  const [retentionDays, setRetentionDays] = useState(policies?.data_retention_days ?? 90);
  const [saving, setSaving] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  const allowExternalId = useId();
  const allowPublicShareId = useId();
  const requireSsoId = useId();
  const retentionId = useId();
  const canEdit = hasPermission(actorRole, "policies:write");

  useEffect(() => {
    if (!policies) return;
    setAllowExternal(policies.allow_external_connectors);
    setAllowPublicShare(policies.allow_public_share);
    setRequireSso(policies.require_sso);
    setRetentionDays(policies.data_retention_days);
    setConflict(false);
  }, [policies]);

  if (loading) {
    return (
      <div
        aria-busy="true"
        className="rounded-lg border border-border bg-surface p-6 text-sm text-text-muted"
      >
        Loading organization policies...
      </div>
    );
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!canEdit || saving) return;
    setSaving(true);
    setConflict(false);
    setError(null);
    setSavedNotice(false);
    try {
      await onSave({
        allow_external_connectors: allowExternal,
        allow_public_share: allowPublicShare,
        require_sso: requireSso,
        data_retention_days: Math.max(1, Number(retentionDays) || 1),
      });
      setSavedNotice(true);
    } catch (err) {
      if (isConflictError(err)) {
        setConflict(true);
      } else {
        setError(err instanceof Error ? err.message : "Failed to save policies.");
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <form
      onSubmit={(e) => void handleSubmit(e)}
      className="space-y-5 rounded-lg border border-border bg-surface p-6"
    >
      {conflict && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-700 dark:text-amber-300"
        >
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Conflict (409): Policies were updated by another admin. Reload the latest version before saving.
            </span>
          </div>
          {onReload && (
            <Button
              variant="outline"
              size="sm"
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
              onClick={onReload}
            >
              Reload latest
            </Button>
          )}
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-md border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
          {error}
        </div>
      )}

      {savedNotice && (
        <div role="status" className="rounded-md border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">
          Policies updated.
        </div>
      )}

      <div className="space-y-3">
        <div className="flex items-center justify-between gap-4 rounded-md border border-border p-3">
          <label htmlFor={allowExternalId} className="cursor-pointer">
            <span className="block text-sm font-medium text-text">Allow external connectors</span>
            <span className="block text-xs text-text-muted">Permit members to connect third-party MCP tools.</span>
          </label>
          <input
            id={allowExternalId}
            type="checkbox"
            checked={allowExternal}
            disabled={!canEdit || saving}
            onChange={(e) => setAllowExternal(e.target.checked)}
            className="h-4 w-4 accent-primary"
          />
        </div>

        <div className="flex items-center justify-between gap-4 rounded-md border border-border p-3">
          <label htmlFor={allowPublicShareId} className="cursor-pointer">
            <span className="block text-sm font-medium text-text">Allow public share links</span>
            <span className="block text-xs text-text-muted">Allow task replays to be shared via public URLs.</span>
          </label>
          <input
            id={allowPublicShareId}
            type="checkbox"
            checked={allowPublicShare}
            disabled={!canEdit || saving}
            onChange={(e) => setAllowPublicShare(e.target.checked)}
            className="h-4 w-4 accent-primary"
          />
        </div>

        <div className="flex items-center justify-between gap-4 rounded-md border border-border p-3">
          <label htmlFor={requireSsoId} className="cursor-pointer">
            <span className="block text-sm font-medium text-text">Require SSO</span>
            <span className="block text-xs text-text-muted">Enforce enterprise single sign-on for all members.</span>
          </label>
          <input
            id={requireSsoId}
            type="checkbox"
            checked={requireSso}
            disabled={!canEdit || saving}
            onChange={(e) => setRequireSso(e.target.checked)}
            className="h-4 w-4 accent-primary"
          />
        </div>

        <div className="flex items-center justify-between gap-4 rounded-md border border-border p-3">
          <label htmlFor={retentionId} className="text-sm font-medium text-text">
            Data retention (days)
          </label>
          <input
            id={retentionId}
            type="number"
            min={1}
            max={3650}
            value={retentionDays}
            disabled={!canEdit || saving}
            onChange={(e) => setRetentionDays(Number(e.target.value))}
            className="h-9 w-28 rounded-md border border-border bg-surface px-2.5 text-sm text-text"
          />
        </div>
      </div>

      <div className="flex justify-end">
        <Button
          type="submit"
          loading={saving}
          disabled={!canEdit}
          leftIcon={<Save className="h-4 w-4" />}
        >
          Save policies
        </Button>
      </div>
    </form>
  );
}
