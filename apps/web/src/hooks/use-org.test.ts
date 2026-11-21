/**
 * Unit tests for useOrg hook.
 *
 * Purpose: Verify org loading, switching orgs clears React Query cache, member invite/role mutations,
 * and policy get/update operations.
 */

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import React from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiClient } from "@/lib/api-client";
import { useOrgStore } from "@/stores/org-store";

import { useOrg } from "./use-org";

function createTestSetup(): {
  client: QueryClient;
  wrapper: React.FC<{ readonly children: React.ReactNode }>;
} {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const wrapper: React.FC<{ readonly children: React.ReactNode }> = ({ children }) =>
    React.createElement(QueryClientProvider, { client }, children);
  return { client, wrapper };
}

describe("useOrg", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useOrgStore.getState().reset();
  });

  it("loads orgs, members, policies, and clears query cache when switching org", async () => {
    const { client, wrapper } = createTestSetup();
    const clearSpy = vi.spyOn(client, "clear");

    vi.spyOn(apiClient, "request").mockImplementation(async (path) => {
      if (path === "/v1/orgs") {
        return [
          { id: "org-1", name: "Acme", slug: "acme", role: "owner" },
          { id: "org-2", name: "Beta", slug: "beta", role: "viewer" },
        ];
      }
      if (path === "/v1/orgs/org-1/members") {
        return [
          {
            id: "m-1",
            user_id: "u-1",
            email: "alice@acme.test",
            role: "owner",
            joined_at: "2026-11-01T00:00:00Z",
          },
        ];
      }
      if (path === "/v1/orgs/org-1/policies") {
        return {
          allow_external_connectors: true,
          allow_public_share: false,
          require_sso: false,
          data_retention_days: 30,
        };
      }
      return [];
    });

    const { result } = renderHook(() => useOrg(), { wrapper });

    await waitFor(() => expect(result.current.activeOrgId).toBe("org-1"));
    await waitFor(() => expect(result.current.members).toHaveLength(1));
    expect(result.current.policies?.data_retention_days).toBe(30);

    act(() => {
      result.current.switchOrg("org-2");
    });

    expect(clearSpy).toHaveBeenCalledTimes(1);
    expect(result.current.activeOrgId).toBe("org-2");
    expect(result.current.role).toBe("viewer");
  });

  it("invites a member, updates role, and updates policies", async () => {
    const { wrapper } = createTestSetup();
    const reqSpy = vi.spyOn(apiClient, "request").mockImplementation(async (path, opts) => {
      if (path === "/v1/orgs") {
        return [{ id: "org-1", name: "Acme", slug: "acme", role: "owner" }];
      }
      if (path === "/v1/orgs/org-1/members" && !opts?.method) return [];
      if (path === "/v1/orgs/org-1/policies" && !opts?.method) {
        return {
          allow_external_connectors: false,
          allow_public_share: false,
          require_sso: false,
          data_retention_days: 30,
        };
      }
      if (path === "/v1/orgs/org-1/members/invite") {
        return {
          id: "m-2",
          user_id: "u-2",
          email: "bob@acme.test",
          role: "member",
          joined_at: "2026-11-20T00:00:00Z",
        };
      }
      if (path === "/v1/orgs/org-1/members/m-2" && opts?.method === "PATCH") {
        return {
          id: "m-2",
          user_id: "u-2",
          email: "bob@acme.test",
          role: "admin",
          joined_at: "2026-11-20T00:00:00Z",
        };
      }
      if (path === "/v1/orgs/org-1/policies" && opts?.method === "PATCH") {
        return {
          allow_external_connectors: true,
          allow_public_share: false,
          require_sso: true,
          data_retention_days: 90,
        };
      }
      return undefined;
    });

    const { result } = renderHook(() => useOrg(), { wrapper });
    await waitFor(() => expect(result.current.activeOrgId).toBe("org-1"));

    await act(async () => {
      await result.current.inviteMember({ email: "bob@acme.test", role: "member" });
      await result.current.updateMemberRole("m-2", "admin");
      await result.current.updatePolicies({ require_sso: true, data_retention_days: 90 });
    });

    expect(reqSpy).toHaveBeenCalledWith("/v1/orgs/org-1/members/invite", {
      method: "POST",
      body: { email: "bob@acme.test", role: "member" },
    });
    expect(reqSpy).toHaveBeenCalledWith("/v1/orgs/org-1/members/m-2", {
      method: "PATCH",
      body: { role: "admin" },
    });
    await waitFor(() => expect(result.current.policies?.require_sso).toBe(true));
  });
});
