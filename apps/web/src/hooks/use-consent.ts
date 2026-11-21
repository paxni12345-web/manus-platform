/**
 * Privacy consent hook backed by apiClient.request and synced with analytics consent state.
 *
 * Purpose: Manage opt-in privacy consents (defaulting to false) and configure analytics emission.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { configureAnalytics } from "@/lib/analytics";
import { apiClient, type ApiClientError } from "@/lib/api-client";

export interface ConsentPreferences {
  readonly analytics: boolean;
  readonly telemetry: boolean;
  readonly marketing: boolean;
  readonly updated_at?: string | null;
}

export interface UpdateConsentInput {
  readonly analytics?: boolean;
  readonly telemetry?: boolean;
  readonly marketing?: boolean;
}

export interface UseConsentOptions {
  readonly enabled?: boolean;
}

export interface UseConsentResult {
  readonly consents: ConsentPreferences;
  readonly isLoading: boolean;
  readonly isError: boolean;
  readonly error: ApiClientError | Error | null;
  readonly isUpdating: boolean;
  readonly updateConsents: (input: UpdateConsentInput) => Promise<ConsentPreferences>;
  readonly refetch: () => Promise<unknown>;
}

export const CONSENT_QUERY_KEY = ["privacy", "consents"] as const;

export const DEFAULT_CONSENTS: ConsentPreferences = {
  analytics: false,
  telemetry: false,
  marketing: false,
};

/** Fetch and update opt-in privacy consents (all default false) and sync analytics consent. */
export function useConsent(options: UseConsentOptions = {}): UseConsentResult {
  const { enabled = true } = options;
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: CONSENT_QUERY_KEY,
    queryFn: () => apiClient.request<ConsentPreferences>("/v1/privacy/consents"),
    enabled,
  });

  const consents: ConsentPreferences = {
    analytics: query.data?.analytics ?? DEFAULT_CONSENTS.analytics,
    telemetry: query.data?.telemetry ?? DEFAULT_CONSENTS.telemetry,
    marketing: query.data?.marketing ?? DEFAULT_CONSENTS.marketing,
    updated_at: query.data?.updated_at ?? null,
  };

  useEffect(() => {
    configureAnalytics({ consentGranted: consents.analytics });
  }, [consents.analytics]);

  const updateMutation = useMutation({
    mutationFn: (input: UpdateConsentInput) =>
      apiClient.request<ConsentPreferences>("/v1/privacy/consents", {
        method: "PATCH",
        body: input,
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(CONSENT_QUERY_KEY, updated);
      configureAnalytics({ consentGranted: updated.analytics });
    },
  });

  return {
    consents,
    isLoading: query.isLoading,
    isError: query.isError,
    error: (query.error as ApiClientError | Error | null) ?? null,
    isUpdating: updateMutation.isPending,
    updateConsents: (input) => updateMutation.mutateAsync(input),
    refetch: () => query.refetch(),
  };
}
