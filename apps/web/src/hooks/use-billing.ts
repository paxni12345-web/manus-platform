/**
 * React Query hook for billing plans, subscription, credits, ledger, invoices, and Stripe checkout.
 *
 * Purpose: Provide typed billing operations for /billing, /billing/credits, and /billing/invoices.
 * Constraints: Zero `any`, strictly typed against E9 billing endpoints, <= 200 LOC.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiClient, type ApiClientError } from "@/lib/api-client";

export interface BillingPlan {
  readonly id: string;
  readonly name: string;
  readonly monthly_credits: string;
  readonly monthly_price_usd: string;
  readonly limits: Readonly<Record<string, number>>;
  readonly features: readonly string[];
}

export interface SubscriptionState {
  readonly owner: string;
  readonly plan_id: string;
  readonly entitled_plan_id: string;
  readonly status: string;
  readonly cancel_at_period_end: boolean;
  readonly current_period_end: string | null;
}

export interface CreditBalanceState {
  readonly owner: string;
  readonly available: string;
  readonly held: string;
  readonly total: string;
  readonly currency: string;
}

export interface LedgerItem {
  readonly id: string;
  readonly owner: string;
  readonly kind: "grant" | "consume" | "refund" | "hold" | "release" | "expire";
  readonly amount: string;
  readonly task_id: string | null;
  readonly ref: string;
  readonly created_at: string;
}

export interface InvoiceItem {
  readonly id: string;
  readonly owner: string;
  readonly stripe_id: string;
  readonly amount: string;
  readonly currency: string;
  readonly status: "pending" | "paid" | "failed" | "refunded" | "void";
  readonly period: string;
  readonly pdf_key: string | null;
}

export interface CheckoutSessionResponse {
  readonly owner: string;
  readonly session_id: string;
  readonly url: string;
}

export interface PortalSessionResponse {
  readonly owner: string;
  readonly url: string;
}

export const BILLING_KEYS = {
  plans: ["billing", "plans"] as const,
  subscription: ["billing", "subscription"] as const,
  credits: ["billing", "credits"] as const,
  ledger: ["billing", "ledger"] as const,
  invoices: ["billing", "invoices"] as const,
} as const;

export interface UseBillingOptions {
  readonly enabled?: boolean;
}

/** Manage billing plans, subscriptions, credit balance, ledger, and Stripe checkout/portal. */
export function useBilling(options: UseBillingOptions = {}) {
  const enabled = options.enabled ?? true;
  const queryClient = useQueryClient();

  const plansQuery = useQuery({
    queryKey: BILLING_KEYS.plans,
    queryFn: () => apiClient.request<{ plans: BillingPlan[] }>("/v1/billing/plans"),
    enabled,
  });

  const subscriptionQuery = useQuery({
    queryKey: BILLING_KEYS.subscription,
    queryFn: () => apiClient.request<SubscriptionState>("/v1/billing/subscription"),
    enabled,
  });

  const creditsQuery = useQuery({
    queryKey: BILLING_KEYS.credits,
    queryFn: () => apiClient.request<CreditBalanceState>("/v1/credits"),
    enabled,
  });

  const ledgerQuery = useQuery({
    queryKey: BILLING_KEYS.ledger,
    queryFn: () => apiClient.request<{ items: LedgerItem[]; count: number }>("/v1/credits/ledger"),
    enabled,
  });

  const checkoutMutation = useMutation({
    mutationFn: (input: { plan_id?: string; topup_credits?: string }) =>
      apiClient.request<CheckoutSessionResponse>("/v1/billing/checkout", {
        method: "POST",
        body: input,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: BILLING_KEYS.subscription });
      void queryClient.invalidateQueries({ queryKey: BILLING_KEYS.credits });
    },
  });

  const topUpMutation = useMutation({
    mutationFn: (credits: string) =>
      apiClient.request<CheckoutSessionResponse>("/v1/credits/topup", {
        method: "POST",
        body: { credits },
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: BILLING_KEYS.credits });
      void queryClient.invalidateQueries({ queryKey: BILLING_KEYS.ledger });
    },
  });

  const portalMutation = useMutation({
    mutationFn: (returnUrl?: string) =>
      apiClient.request<PortalSessionResponse>("/v1/billing/portal", {
        method: "POST",
        body: { return_url: returnUrl ?? "/billing" },
      }),
  });

  const cancelMutation = useMutation({
    mutationFn: () =>
      apiClient.request<SubscriptionState>("/v1/billing/subscription/cancel", {
        method: "POST",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: BILLING_KEYS.subscription });
    },
  });

  return {
    plans: plansQuery.data?.plans ?? [],
    subscription: subscriptionQuery.data ?? null,
    credits: creditsQuery.data ?? null,
    ledger: ledgerQuery.data?.items ?? [],
    isLoading:
      plansQuery.isLoading || subscriptionQuery.isLoading || creditsQuery.isLoading,
    error: (plansQuery.error ??
      subscriptionQuery.error ??
      creditsQuery.error ??
      null) as ApiClientError | Error | null,
    startCheckout: checkoutMutation.mutateAsync,
    startTopUp: topUpMutation.mutateAsync,
    openPortal: portalMutation.mutateAsync,
    cancelSubscription: cancelMutation.mutateAsync,
    isMutating:
      checkoutMutation.isPending ||
      topUpMutation.isPending ||
      portalMutation.isPending ||
      cancelMutation.isPending,
  };
}
