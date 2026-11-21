/**
 * Organization management hook backed by useOrgStore, TanStack Query, and apiClient.request.
 *
 * Purpose: Manage active organization switching (clearing React Query cache), member invites/roles,
 * and organization security/feature policies.
 */

"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect } from "react";

import { apiClient, type ApiClientError } from "@/lib/api-client";
import { useOrgStore, type OrgRole, type OrgSummary } from "@/stores/org-store";

export interface OrgMember {
  readonly id: string;
  readonly user_id: string;
  readonly email: string;
  readonly name?: string | null;
  readonly role: OrgRole;
  readonly joined_at: string;
}

export interface InviteMemberInput {
  readonly email: string;
  readonly role: OrgRole;
}

export interface OrgPolicies {
  readonly allow_external_connectors: boolean;
  readonly allow_public_share: boolean;
  readonly require_sso: boolean;
  readonly data_retention_days: number;
}

export type UpdateOrgPoliciesInput = Partial<OrgPolicies>;

export interface UseOrgOptions {
  readonly enabled?: boolean;
}

export interface UseOrgResult {
  readonly activeOrg: OrgSummary | null;
  readonly activeOrgId: string | null;
  readonly orgs: readonly OrgSummary[];
  readonly role: OrgRole;
  readonly members: readonly OrgMember[];
  readonly policies: OrgPolicies | null;
  readonly isLoading: boolean;
  readonly error: ApiClientError | Error | null;
  readonly switchOrg: (orgOrId: OrgSummary | string) => void;
  readonly inviteMember: (input: InviteMemberInput) => Promise<OrgMember>;
  readonly updateMemberRole: (memberId: string, role: OrgRole) => Promise<OrgMember>;
  readonly removeMember: (memberId: string) => Promise<void>;
  readonly updatePolicies: (input: UpdateOrgPoliciesInput) => Promise<OrgPolicies>;
}

const enc = encodeURIComponent;

/** Manage active organization context, member roster, and org policies. */
export function useOrg(options: UseOrgOptions = {}): UseOrgResult {
  const { enabled = true } = options;
  const queryClient = useQueryClient();

  const activeOrg = useOrgStore((s) => s.activeOrg);
  const activeOrgId = useOrgStore((s) => s.activeOrgId);
  const orgs = useOrgStore((s) => s.orgs);
  const role = useOrgStore((s) => s.role);
  const setActiveOrg = useOrgStore((s) => s.setActiveOrg);
  const setActiveOrgId = useOrgStore((s) => s.setActiveOrgId);
  const setOrgs = useOrgStore((s) => s.setOrgs);

  const orgsQuery = useQuery({
    queryKey: ["orgs"],
    queryFn: () => apiClient.request<OrgSummary[]>("/v1/orgs"),
    enabled,
  });

  useEffect(() => {
    if (orgsQuery.data) {
      setOrgs(orgsQuery.data);
    }
  }, [orgsQuery.data, setOrgs]);

  const membersQuery = useQuery({
    queryKey: ["orgs", activeOrgId, "members"],
    queryFn: () => apiClient.request<OrgMember[]>(`/v1/orgs/${enc(activeOrgId ?? "")}/members`),
    enabled: enabled && Boolean(activeOrgId),
  });

  const policiesQuery = useQuery({
    queryKey: ["orgs", activeOrgId, "policies"],
    queryFn: () => apiClient.request<OrgPolicies>(`/v1/orgs/${enc(activeOrgId ?? "")}/policies`),
    enabled: enabled && Boolean(activeOrgId),
  });

  const switchOrg = useCallback(
    (orgOrId: OrgSummary | string) => {
      if (typeof orgOrId === "string") {
        setActiveOrgId(orgOrId);
      } else {
        setActiveOrg(orgOrId);
      }
      queryClient.clear();
    },
    [queryClient, setActiveOrg, setActiveOrgId],
  );

  const inviteMutation = useMutation({
    mutationFn: (input: InviteMemberInput) =>
      apiClient.request<OrgMember>(`/v1/orgs/${enc(activeOrgId ?? "")}/members/invite`, {
        method: "POST",
        body: input,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["orgs", activeOrgId, "members"] });
    },
  });

  const roleMutation = useMutation({
    mutationFn: ({ memberId, nextRole }: { memberId: string; nextRole: OrgRole }) =>
      apiClient.request<OrgMember>(
        `/v1/orgs/${enc(activeOrgId ?? "")}/members/${enc(memberId)}`,
        { method: "PATCH", body: { role: nextRole } },
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["orgs", activeOrgId, "members"] });
    },
  });

  const removeMutation = useMutation({
    mutationFn: (memberId: string) =>
      apiClient.request<void>(
        `/v1/orgs/${enc(activeOrgId ?? "")}/members/${enc(memberId)}`,
        { method: "DELETE" },
      ),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["orgs", activeOrgId, "members"] });
    },
  });

  const policiesMutation = useMutation({
    mutationFn: (input: UpdateOrgPoliciesInput) =>
      apiClient.request<OrgPolicies>(`/v1/orgs/${enc(activeOrgId ?? "")}/policies`, {
        method: "PATCH",
        body: input,
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["orgs", activeOrgId, "policies"], updated);
    },
  });

  return {
    activeOrg,
    activeOrgId,
    orgs,
    role,
    members: membersQuery.data ?? [],
    policies: policiesQuery.data ?? null,
    isLoading: orgsQuery.isLoading || membersQuery.isLoading || policiesQuery.isLoading,
    error:
      ((orgsQuery.error ?? membersQuery.error ?? policiesQuery.error) as
        | ApiClientError
        | Error
        | null) ?? null,
    switchOrg,
    inviteMember: (input) => inviteMutation.mutateAsync(input),
    updateMemberRole: (memberId, nextRole) => roleMutation.mutateAsync({ memberId, nextRole }),
    removeMember: (memberId) => removeMutation.mutateAsync(memberId),
    updatePolicies: (input) => policiesMutation.mutateAsync(input),
  };
}
