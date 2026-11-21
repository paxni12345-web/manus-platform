/**
 * Privacy consents and data request settings page gated by the `privacy` feature flag.
 */

"use client";

import { ErrorBoundaryCard } from "@/components/common/ErrorBoundaryCard";
import { NotFoundState } from "@/components/common/NotFoundState";
import { ConsentToggles } from "@/components/privacy/ConsentToggles";
import { DataRequestPanel } from "@/components/privacy/DataRequestPanel";
import { useConsent } from "@/hooks/use-consent";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { apiClient } from "@/lib/api-client";

/** Privacy & data governance settings page. */
export default function PrivacySettingsPage() {
  const enabled = useFeatureFlag("privacy");
  const { consents, isLoading, error, updateConsents, refetch } = useConsent({ enabled });

  if (!enabled) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10">
        <NotFoundState
          title="Privacy settings unavailable"
          description="Privacy controls are currently disabled."
        />
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-2xl font-semibold text-text">Privacy &amp; Data</h1>
        <p className="text-sm text-text-muted">
          Manage opt-in consent preferences, data exports, and account deletion.
        </p>
      </div>

      {error && <ErrorBoundaryCard error={error} onRetry={() => void refetch()} />}

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-text">Consent preferences</h2>
        <ConsentToggles consents={consents} loading={isLoading} onUpdate={updateConsents} />
      </section>

      <section className="space-y-3">
        <h2 className="text-base font-semibold text-text">Data requests</h2>
        <DataRequestPanel
          onExport={() => apiClient.request<void>("/v1/privacy/export", { method: "POST" })}
          onDeleteAccount={(password) =>
            apiClient.request<void>("/v1/privacy/delete", {
              method: "POST",
              body: { password },
            })
          }
        />
      </section>
    </main>
  );
}
