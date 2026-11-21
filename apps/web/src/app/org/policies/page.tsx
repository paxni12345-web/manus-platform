/**
 * Organization security policies page gated by the `org` feature flag.
 */

"use client";

import { useQueryClient } from "@tanstack/react-query";

import { ErrorBoundaryCard } from "@/components/common/ErrorBoundaryCard";
import { NotFoundState } from "@/components/common/NotFoundState";
import { PolicyEditor } from "@/components/org/PolicyEditor";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { useOrg } from "@/hooks/use-org";

/** Organization policies configuration page. */
export default function OrgPoliciesPage() {
  const enabled = useFeatureFlag("org");
  const queryClient = useQueryClient();
  const { activeOrgId, role, policies, isLoading, error, updatePolicies } = useOrg({ enabled });

  if (!enabled) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10">
        <NotFoundState
          title="Organization policies unavailable"
          description="Organization management is currently disabled."
        />
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Organization Policies</h1>
        <p className="text-sm text-text-muted">
          Configure external connectors, public sharing, SSO enforcement, and retention.
        </p>
      </div>

      {error && <ErrorBoundaryCard error={error} />}

      <PolicyEditor
        policies={policies}
        actorRole={role}
        loading={isLoading}
        onSave={updatePolicies}
        onReload={() => {
          void queryClient.invalidateQueries({ queryKey: ["orgs", activeOrgId, "policies"] });
        }}
      />
    </main>
  );
}
