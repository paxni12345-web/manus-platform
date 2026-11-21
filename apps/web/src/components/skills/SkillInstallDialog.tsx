/**
 * Confirmation dialog for installing a skill after reviewing its permissions.
 *
 * Purpose: Require explicit user confirmation before installing a skill.
 */

"use client";

import { useEffect, useId, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import type { SkillItem } from "@/hooks/use-skills";

import { SkillPermissionList } from "./SkillPermissionList";

export interface SkillInstallDialogProps {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly skill: SkillItem | null;
  readonly permissions?: readonly string[];
  readonly onConfirm: (skill: SkillItem) => Promise<void> | void;
  readonly loading?: boolean;
}

/** Modal dialog requiring explicit checkbox confirmation before installing a skill. */
export function SkillInstallDialog({
  open,
  onOpenChange,
  skill,
  permissions = [],
  onConfirm,
  loading = false,
}: SkillInstallDialogProps) {
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const checkboxId = useId();

  useEffect(() => {
    if (open) {
      setConfirmed(false);
      setError(null);
    }
  }, [open, skill?.id]);

  if (!skill) return null;

  const handleInstall = async () => {
    if (!confirmed) {
      setError("Please confirm that you want to install this skill.");
      return;
    }
    setError(null);
    try {
      await onConfirm(skill);
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to install skill.");
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={`Install ${skill.name}`}
      description={`Version ${skill.version} · Review permissions before installing.`}
    >
      <div className="space-y-4">
        <p className="text-sm text-text-muted">{skill.description}</p>

        <div className="space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-text-muted">
            Required permissions
          </h3>
          <SkillPermissionList permissions={permissions} />
        </div>

        <label
          htmlFor={checkboxId}
          className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border bg-surface-elevated p-3 text-sm text-text"
        >
          <input
            id={checkboxId}
            type="checkbox"
            checked={confirmed}
            onChange={(e) => {
              setConfirmed(e.target.checked);
              if (e.target.checked) setError(null);
            }}
            className="mt-0.5 h-4 w-4 rounded border-border text-primary focus:ring-primary"
          />
          <span>I have reviewed these permissions and confirm installing this skill.</span>
        </label>

        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={() => onOpenChange(false)} disabled={loading}>
            Cancel
          </Button>
          <Button
            variant="primary"
            loading={loading}
            disabled={!confirmed || loading}
            onClick={handleInstall}
          >
            Confirm Install
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
