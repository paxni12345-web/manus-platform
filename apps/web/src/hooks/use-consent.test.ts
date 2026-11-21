/**
 * Unit tests for useConsent hook.
 *
 * Purpose: Verify opt-in defaults (all false), API fetch/update via apiClient.request,
 * and synchronization with configureAnalytics/trackEvent.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import React from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { configureAnalytics, resetAnalytics, trackEvent } from "@/lib/analytics";
import { apiClient } from "@/lib/api-client";

import { useConsent } from "./use-consent";

function createWrapper(): React.FC<{ readonly children: React.ReactNode }> {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return ({ children }) =>
    React.createElement(QueryClientProvider, { client }, children);
}

describe("useConsent", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    resetAnalytics();
  });

  afterEach(() => {
    resetAnalytics();
  });

  it("defaults all consents to false and blocks analytics until opted in", async () => {
    const transport = vi.fn();
    configureAnalytics({ transport });
    vi.spyOn(apiClient, "request").mockResolvedValueOnce({
      analytics: false,
      telemetry: false,
      marketing: false,
    });

    const { result } = renderHook(() => useConsent(), { wrapper: createWrapper() });

    expect(result.current.consents).toMatchObject({
      analytics: false,
      telemetry: false,
      marketing: false,
    });
    expect(trackEvent("page_view")).toBe(false);
    expect(transport).not.toHaveBeenCalled();

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(trackEvent("page_view")).toBe(false);
  });

  it("updates consents via apiClient.request and enables analytics when opted in", async () => {
    const transport = vi.fn();
    configureAnalytics({ transport });
    const reqSpy = vi
      .spyOn(apiClient, "request")
      .mockResolvedValueOnce({
        analytics: false,
        telemetry: false,
        marketing: false,
      })
      .mockResolvedValueOnce({
        analytics: true,
        telemetry: false,
        marketing: false,
      });

    const { result } = renderHook(() => useConsent(), { wrapper: createWrapper() });
    await waitFor(() => expect(result.current.isLoading).toBe(false));

    await act(async () => {
      await result.current.updateConsents({ analytics: true });
    });

    expect(reqSpy).toHaveBeenLastCalledWith("/v1/privacy/consents", {
      method: "PATCH",
      body: { analytics: true },
    });
    await waitFor(() => expect(result.current.consents.analytics).toBe(true));
    expect(trackEvent("task_started", { mode: "fast" })).toBe(true);
    expect(transport).toHaveBeenCalledTimes(1);
  });
});
