/**
 * Organization members management page gated by the `org` feature flag.
 */

"use client";

import { UserPlus } from "lucide-react";
import { useState } from "react";

import { ErrorBoundaryCard } from "@/components/common/ErrorBoundaryCard";
import { NotFoundState } from "@/components/common/NotFoundState";
import { InviteDialog } from "@/components/org/InviteDialog";
import { MemberTable } from "@/components/org/MemberTable";
import { Button } from "@/components/ui/Button";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useOrg } from "@/hooks/use-org";
import { hasPermission } from "@/lib/permissions";
import { useAuthStore } from "@/stores/auth-store";

/** Organization member roster and invite page. */
export default function OrgMembersPage() {
  const enabled = useFeatureFlag("org");
  const [inviteOpen, setInviteOpen] = useState(false);
  const currentUserId = useAuthStore((s) => s.user?.id);
  const {
    role,
    members,
    isLoading,
    error,
    inviteMember,
    updateMemberRole,
    removeMember,
  } = useOrg({ enabled });

  if (!enabled) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10">
        <NotFoundState
          title="Organization members unavailable"
          description="Organization management is currently disabled."
        />
      </main>
    );
  }

  const canInvite = hasPermission(role, "members:invite");

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-text">Members</h1>
          <p className="text-sm text-text-muted">
            Manage team access and role assignments.
          </p>
        </div>

        {canInvite && (
          <Button
            leftIcon={<UserPlus className="h-4 w-4" />}
            onClick={() => setInviteOpen(true)}
          >
            Invite member
          </Button>
        )}
      </div>

      {error && <ErrorBoundaryCard error={error} />}

      <MemberTable
        members={members}
        actorRole={role}
        currentUserId={currentUserId}
        loading={isLoading}
        onRoleChange={async (memberId, nextRole) => {
          await updateMemberRole(memberId, nextRole);
        }}
        onRemove={removeMember}
      />

      <InviteDialog
        open={inviteOpen}
        onOpenChange={setInviteOpen}
        actorRole={role}
        onInvite={inviteMember}
      />
    </main>
  );
}
