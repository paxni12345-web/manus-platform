/**
 * Modal dialog for inviting a new organization member with email validation and RBAC role selection.
 *
 * Purpose: Validate email format client-side and respect canAssignRole before calling onInvite.
 */

"use client";

import { useId, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import type { InviteMemberInput } from "@/hooks/use-org";
import { hasPermission } from "@/lib/permissions";
import type { OrgRole } from "@/stores/org-store";

import { RoleSelect } from "./RoleSelect";

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export interface InviteDialogProps {
  readonly open: boolean;
  readonly onOpenChange: (open: boolean) => void;
  readonly actorRole: OrgRole;
  readonly onInvite: (input: InviteMemberInput) => Promise<unknown>;
}

/** Accessible dialog for inviting members with email validation and role assignment. */
export function InviteDialog({ open, onOpenChange, actorRole, onInvite }: InviteDialogProps) {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<OrgRole>("member");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const emailId = useId();
  const roleId = useId();
  const canInvite = hasPermission(actorRole, "members:invite");

  const handleClose = (nextOpen: boolean) => {
    if (!nextOpen) {
      setEmail("");
      setRole("member");
      setError(null);
    }
    onOpenChange(nextOpen);
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = email.trim();
    if (!trimmed) {
      setError("Email address is required.");
      return;
    }
    if (!EMAIL_REGEX.test(trimmed)) {
      setError("Please enter a valid email address.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      await onInvite({ email: trimmed, role });
      handleClose(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send invitation.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={handleClose}
      title="Invite member"
      description="Send an invitation to join your organization."
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
        <div>
          <label htmlFor={emailId} className="mb-1 block text-sm font-medium text-text">
            Email address
          </label>
          <input
            id={emailId}
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="colleague@company.com"
            disabled={!canInvite || submitting}
            className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          />
        </div>

        <div>
          <label htmlFor={roleId} className="mb-1 block text-sm font-medium text-text">
            Role
          </label>
          <RoleSelect
            id={roleId}
            value={role}
            actorRole={actorRole}
            disabled={!canInvite || submitting}
            onChange={setRole}
            className="w-full"
          />
        </div>

        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-2">
          <Button variant="outline" onClick={() => handleClose(false)} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" loading={submitting} disabled={!canInvite}>
            Send Invite
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
