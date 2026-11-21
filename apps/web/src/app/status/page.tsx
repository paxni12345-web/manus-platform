/**
 * Platform health and readiness status page gated by the `status` feature flag.
 */

"use client";

import type { HealthResponse, ReadinessResponse } from "@agent/contracts";
import { useQuery } from "@tanstack/react-query";
import { Activity, RefreshCw } from "lucide-react";

import { ErrorBoundaryCard } from "@/components/common/ErrorBoundaryCard";
import { NotFoundState } from "@/components/common/NotFoundState";
import { Button } from "@/components/ui/Button";
import { useFeatureFlag } from "@/hooks/use-feature-flag";
import { apiClient } from "@/lib/api-client";

/** Service health and readiness dashboard page. */
export default function StatusPage() {
  const enabled = useFeatureFlag("status");

  const healthQuery = useQuery({
    queryKey: ["system", "health"],
    queryFn: () => apiClient.request<HealthResponse>("/health"),
    enabled,
  });

  const readyQuery = useQuery({
    queryKey: ["system", "ready"],
    queryFn: () => apiClient.request<ReadinessResponse>("/ready"),
    enabled,
  });

  if (!enabled) {
    return (
      <main className="mx-auto max-w-3xl px-4 py-10">
        <NotFoundState
          title="System status unavailable"
          description="The status dashboard is currently disabled."
        />
      </main>
    );
  }

  const error = healthQuery.error ?? readyQuery.error;

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-text">System Status</h1>
          <p className="text-sm text-text-muted">Live API health and readiness probes.</p>
        </div>
        <Button
          variant="outline"
          size="sm"
          leftIcon={<RefreshCw className="h-4 w-4" />}
          onClick={() => {
            void healthQuery.refetch();
            void readyQuery.refetch();
          }}
        >
          Refresh
        </Button>
      </div>

      {error && (
        <ErrorBoundaryCard
          error={error}
          onRetry={() => {
            void healthQuery.refetch();
            void readyQuery.refetch();
          }}
        />
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-lg border border-border bg-surface p-5">
          <div className="flex items-center gap-2 text-sm font-medium text-text-muted">
            <Activity className="h-4 w-4" aria-hidden="true" />
            API Health
          </div>
          <div className="mt-2 text-lg font-semibold capitalize text-text">
            {healthQuery.isLoading ? "Checking..." : healthQuery.data?.status ?? "Unknown"}
          </div>
        </div>

        <div className="rounded-lg border border-border bg-surface p-5">
          <div className="flex items-center gap-2 text-sm font-medium text-text-muted">
            <Activity className="h-4 w-4" aria-hidden="true" />
            Readiness
          </div>
          <div className="mt-2 text-lg font-semibold capitalize text-text">
            {readyQuery.isLoading ? "Checking..." : readyQuery.data?.status ?? "Unknown"}
          </div>
        </div>
      </div>
    </main>
  );
}
