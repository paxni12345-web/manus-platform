/**
 * Organization member roster table with RBAC-gated role editing and removal confirmation.
 *
 * Purpose: Display org members and enforce hasPermission/canAssignRole before allowing mutations.
 */

"use client";

import { Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import type { OrgMember } from "@/hooks/use-org";
import { canAssignRole, hasPermission } from "@/lib/permissions";
import type { OrgRole } from "@/stores/org-store";

import { RoleSelect } from "./RoleSelect";

export interface MemberTableProps {
  readonly members: readonly OrgMember[];
  readonly actorRole: OrgRole;
  readonly currentUserId?: string;
  readonly loading?: boolean;
  readonly onRoleChange?: (memberId: string, role: OrgRole) => Promise<void> | void;
  readonly onRemove?: (memberId: string) => Promise<void> | void;
}

/** Table displaying organization members with permission-gated role changes and removal. */
export function MemberTable({
  members,
  actorRole,
  currentUserId,
  loading = false,
  onRoleChange,
  onRemove,
}: MemberTableProps) {
  const [pendingRemove, setPendingRemove] = useState<OrgMember | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const canManage = hasPermission(actorRole, "members:manage");

  if (loading) {
    return (
      <div
        aria-busy="true"
        aria-label="Loading members"
        className="rounded-lg border border-border bg-surface p-6 text-sm text-text-muted"
      >
        Loading organization members...
      </div>
    );
  }

  if (members.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-6 text-center text-sm text-text-muted">
        No members found in this organization.
      </div>
    );
  }

  const handleConfirmRemove = async () => {
    if (!pendingRemove || !onRemove) return;
    setBusyId(pendingRemove.id);
    try {
      await onRemove(pendingRemove.id);
      setPendingRemove(null);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border bg-surface-elevated text-xs uppercase text-text-muted">
            <tr>
              <th className="px-4 py-3 font-medium">Member</th>
              <th className="px-4 py-3 font-medium">Role</th>
              <th className="px-4 py-3 font-medium">Joined</th>
              {canManage && <th className="px-4 py-3 text-right font-medium">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {members.map((member) => {
              const isSelf = Boolean(currentUserId && member.user_id === currentUserId);
              const canEditMember = canManage && !isSelf && canAssignRole(actorRole, member.role);
              return (
                <tr key={member.id} className="hover:bg-surface-elevated/50">
                  <td className="px-4 py-3">
                    <div className="font-medium text-text">{member.name || member.email}</div>
                    {member.name && <div className="text-xs text-text-muted">{member.email}</div>}
                  </td>
                  <td className="px-4 py-3">
                    {canEditMember && onRoleChange ? (
                      <RoleSelect
                        value={member.role}
                        actorRole={actorRole}
                        disabled={busyId === member.id}
                        ariaLabel={`Role for ${member.email}`}
                        onChange={(nextRole) => {
                          void onRoleChange(member.id, nextRole);
                        }}
                      />
                    ) : (
                      <span className="inline-flex rounded-full bg-surface-elevated px-2.5 py-0.5 text-xs font-medium capitalize text-text">
                        {member.role}
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-text-muted">
                    {new Date(member.joined_at).toLocaleDateString()}
                  </td>
                  {canManage && (
                    <td className="px-4 py-3 text-right">
                      {canEditMember && onRemove ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Remove ${member.email}`}
                          disabled={busyId === member.id}
                          leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                          onClick={() => setPendingRemove(member)}
                        >
                          Remove
                        </Button>
                      ) : (
                        <span className="text-xs text-text-muted">—</span>
                      )}
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <Dialog
        open={pendingRemove !== null}
        onOpenChange={(open) => {
          if (!open) setPendingRemove(null);
        }}
        title="Remove member"
        description={
          pendingRemove
            ? `Remove ${pendingRemove.email} from this organization? They will lose access immediately.`
            : undefined
        }
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="outline" onClick={() => setPendingRemove(null)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={busyId !== null}
              onClick={() => void handleConfirmRemove()}
            >
              Confirm
            </Button>
          </div>
        }
      >
        <p className="text-sm text-text-muted">This action can be reversed by sending a new invite.</p>
      </Dialog>
    </>
  );
}
