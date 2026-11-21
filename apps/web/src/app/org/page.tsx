/**
 * Organization overview and switcher page gated by the `org` feature flag.
 */

"use client";

import { Building2, Shield, Users } from "lucide-react";
import Link from "next/link";

import { ErrorBoundaryCard } from "@/components/common/ErrorBoundaryCard";
import { NotFoundState } from "@/components/common/NotFoundState";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useOrg } from "@/hooks/use-org";

/** Organization overview page with workspace switcher and sub-route links. */
export default function OrgPage() {
  const enabled = useFeatureFlag("org");
  const { activeOrg, orgs, role, members, isLoading, error, switchOrg } = useOrg({ enabled });

  if (!enabled) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-10">
        <NotFoundState
          title="Organizations unavailable"
          description="Organization management is currently disabled."
        />
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-4xl space-y-6 px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-text">Organization</h1>
          <p className="text-sm text-text-muted">
            Manage your active organization, team members, and security policies.
          </p>
        </div>

        {orgs.length > 0 && (
          <select
            aria-label="Active organization"
            value={activeOrg?.id ?? ""}
            onChange={(e) => switchOrg(e.target.value)}
            className="h-9 rounded-md border border-border bg-surface px-3 text-sm text-text"
          >
            {orgs.map((org) => (
              <option key={org.id} value={org.id}>
                {org.name} ({org.role})
              </option>
            ))}
          </select>
        )}
      </div>

      {error && <ErrorBoundaryCard error={error} />}

      {isLoading ? (
        <div className="rounded-lg border border-border bg-surface p-6 text-sm text-text-muted">
          Loading organization details...
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-lg border border-border bg-surface p-5">
            <div className="flex items-center gap-2 text-sm font-medium text-text-muted">
              <Building2 className="h-4 w-4" aria-hidden="true" />
              Active workspace
            </div>
            <div className="mt-2 text-lg font-semibold text-text">
              {activeOrg?.name ?? "No organization selected"}
            </div>
            <div className="mt-1 text-xs capitalize text-text-muted">Your role: {role}</div>
          </div>

          <div className="rounded-lg border border-border bg-surface p-5">
            <div className="flex items-center gap-2 text-sm font-medium text-text-muted">
              <Users className="h-4 w-4" aria-hidden="true" />
              Team size
            </div>
            <div className="mt-2 text-lg font-semibold text-text">{members.length} members</div>
            <Link href="/org/members" className="mt-1 inline-block text-xs font-medium text-primary hover:underline">
              Manage members
            </Link>
          </div>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <Link
          href="/org/members"
          className="flex items-center gap-3 rounded-lg border border-border bg-surface p-4 hover:bg-surface-elevated"
        >
          <Users className="h-5 w-5 text-primary" aria-hidden="true" />
          <div>
            <div className="text-sm font-semibold text-text">Members &amp; Roles</div>
            <div className="text-xs text-text-muted">Invite teammates and manage RBAC roles.</div>
          </div>
        </Link>

        <Link
          href="/org/policies"
          className="flex items-center gap-3 rounded-lg border border-border bg-surface p-4 hover:bg-surface-elevated"
        >
          <Shield className="h-5 w-5 text-primary" aria-hidden="true" />
          <div>
            <div className="text-sm font-semibold text-text">Security Policies</div>
            <div className="text-xs text-text-muted">Configure SSO, sharing, and retention rules.</div>
          </div>
        </Link>
      </div>
    </main>
  );
}
