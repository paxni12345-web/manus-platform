/**
 * Zustand store for active organization context and member role.
 *
 * Purpose: Track the user's active organization, list of organizations, and current RBAC role.
 */

import { create } from "zustand";

export type OrgRole = "owner" | "admin" | "member" | "viewer";

export interface OrgSummary {
  readonly id: string;
  readonly name: string;
  readonly slug: string;
  readonly role: OrgRole;
  readonly plan?: string;
}

export interface OrgStoreState {
  readonly activeOrgId: string | null;
  readonly activeOrg: OrgSummary | null;
  readonly orgs: readonly OrgSummary[];
  readonly role: OrgRole;
}

export interface OrgStoreActions {
  readonly setActiveOrg: (org: OrgSummary | null) => void;
  readonly setActiveOrgId: (id: string | null) => void;
  readonly setOrgs: (orgs: readonly OrgSummary[]) => void;
  readonly reset: () => void;
}

export type OrgStore = OrgStoreState & OrgStoreActions;

const initialOrgState: OrgStoreState = {
  activeOrgId: null,
  activeOrg: null,
  orgs: [],
  role: "member",
};

export const useOrgStore = create<OrgStore>((set) => ({
  ...initialOrgState,

  setActiveOrg: (org) =>
    set(() => ({
      activeOrg: org,
      activeOrgId: org?.id ?? null,
      role: org?.role ?? "member",
    })),

  setActiveOrgId: (id) =>
    set((state) => {
      if (!id) {
        return { activeOrgId: null, activeOrg: null, role: "member" };
      }
      const matched = state.orgs.find((o) => o.id === id) ?? null;
      return {
        activeOrgId: id,
        activeOrg: matched,
        role: matched?.role ?? state.role,
      };
    }),

  setOrgs: (orgs) =>
    set((state) => {
      const current = orgs.find((o) => o.id === state.activeOrgId) ?? orgs[0] ?? null;
      return {
        orgs,
        activeOrg: current,
        activeOrgId: current?.id ?? null,
        role: current?.role ?? "member",
      };
    }),

  reset: () => set(() => ({ ...initialOrgState })),
}));
