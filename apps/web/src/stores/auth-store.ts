/**
 * Zustand store managing authenticated user profile, session status, and quota summary.
 *
 * Purpose: Provide reactive multi-user auth and quota state across AppShell, settings, and guards.
 * Security invariant: Relies on in-memory session state from @/lib/auth (never Web Storage tokens).
 */

import type { QuotaState, UserProfileResponse } from "@agent/contracts";
import { create } from "zustand";

import type { ApiClient } from "@/lib/api-client";
import { clearSession, getSessionSnapshot } from "@/lib/auth";

export type AuthStatus = "unknown" | "authenticated" | "unauthenticated";

export interface AuthStoreState {
  readonly user: UserProfileResponse | null;
  readonly quota: QuotaState | null;
  readonly status: AuthStatus;
  readonly isLoading: boolean;
  readonly error: string | null;
}

export interface AuthStoreActions {
  readonly setUser: (user: UserProfileResponse | null) => void;
  readonly setQuota: (quota: QuotaState | null) => void;
  readonly setAuthenticated: (user: UserProfileResponse, quota?: QuotaState | null) => void;
  readonly setLoading: (loading: boolean) => void;
  readonly setError: (error: string | null) => void;
  readonly syncFromSession: () => void;
  readonly logout: (client?: Pick<ApiClient, "logout">) => Promise<void>;
  readonly reset: () => void;
}

export type AuthStore = AuthStoreState & AuthStoreActions;

const initialAuthState: AuthStoreState = {
  user: null,
  quota: null,
  status: "unknown",
  isLoading: false,
  error: null,
};

export const useAuthStore = create<AuthStore>((set) => ({
  ...initialAuthState,

  setUser: (user) =>
    set(() => ({
      user,
      status: user ? "authenticated" : "unauthenticated",
      error: null,
    })),

  setQuota: (quota) => set(() => ({ quota })),

  setAuthenticated: (user, quota = null) =>
    set(() => ({
      user,
      quota,
      status: "authenticated",
      isLoading: false,
      error: null,
    })),

  setLoading: (isLoading) => set(() => ({ isLoading })),

  setError: (error) => set(() => ({ error, isLoading: false })),

  syncFromSession: () =>
    set((state) => {
      const snapshot = getSessionSnapshot();
      if (!snapshot.isAuthenticated) {
        return {
          user: null,
          quota: null,
          status: "unauthenticated",
        };
      }
      return {
        status: state.user ? "authenticated" : state.status,
      };
    }),

  logout: async (client) => {
    set(() => ({ isLoading: true, error: null }));
    try {
      if (client) {
        await client.logout();
      } else {
        clearSession();
      }
    } finally {
      clearSession();
      set(() => ({
        user: null,
        quota: null,
        status: "unauthenticated",
        isLoading: false,
        error: null,
      }));
    }
  },

  reset: () => set(() => ({ ...initialAuthState })),
}));
