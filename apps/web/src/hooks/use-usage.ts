/**
 * React Query hook fetching user quota status and cost breakdown via ApiClient.
 *
 * Purpose: Provide reactive monthly budget quota and model/tool cost breakdown while syncing auth-store.
 * Constraints: Zero `any`, strictly typed against @agent/contracts UsageResponse, < 110 LOC.
 */

"use client";

import type { CostBreakdown, QuotaState, UsageResponse } from "@agent/contracts";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo } from "react";

import { apiClient, type ApiClientError } from "@/lib/api-client";
import { useAuthStore } from "@/stores/auth-store";

export const USAGE_QUERY_KEY = ["usage"] as const;

export interface UseUsageOptions {
  readonly enabled?: boolean;
}

export interface UseUsageResult {
  readonly data: UsageResponse | undefined;
  readonly quota: QuotaState | null;
  readonly breakdown: CostBreakdown | null;
  readonly usagePct: number;
  readonly isLoading: boolean;
  readonly isError: boolean;
  readonly error: ApiClientError | Error | null;
  readonly refetch: () => Promise<unknown>;
}

function computeUsagePercent(quota: QuotaState | null): number {
  if (!quota) return 0;
  const limit = Number.parseFloat(quota.monthly_limit_usd);
  const used = Number.parseFloat(quota.monthly_used_usd);
  if (!Number.isFinite(limit) || limit <= 0 || !Number.isFinite(used) || used < 0) {
    return 0;
  }
  return Math.round((used / limit) * 1000) / 10;
}

/** Query current monthly quota and cost breakdown from `/v1/usage` and sync auth-store. */
export function useUsage(options: UseUsageOptions = {}): UseUsageResult {
  const enabled = options.enabled ?? true;
  const storeQuota = useAuthStore((state) => state.quota);
  const setQuota = useAuthStore((state) => state.setQuota);

  const query = useQuery({
    queryKey: USAGE_QUERY_KEY,
    queryFn: () => apiClient.getUsage(),
    enabled,
  });

  useEffect(() => {
    if (query.data?.quota) {
      setQuota(query.data.quota);
    }
  }, [query.data, setQuota]);

  const quota = query.data?.quota ?? storeQuota ?? null;
  const breakdown = query.data?.breakdown ?? null;
  const usagePct = useMemo(() => computeUsagePercent(quota), [quota]);

  return {
    data: query.data,
    quota,
    breakdown,
    usagePct,
    isLoading: query.isLoading,
    isError: query.isError,
    error: (query.error as ApiClientError | Error | null) ?? null,
    refetch: () => query.refetch(),
  };
}
