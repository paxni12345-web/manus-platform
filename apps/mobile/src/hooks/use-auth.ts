/**
 * Authentication & session hook using OAuth 2.0 PKCE + OS Keychain/Keystore via secure-store.
 */

import type { Locale, OAuthProvider, UserProfileResponse } from "@agent/contracts";
import * as AuthSession from "expo-auth-session";
import * as Crypto from "expo-crypto";
import * as WebBrowser from "expo-web-browser";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { apiClient, getApiBaseUrl } from "@/lib/api-client";
import { DEFAULT_LOCALE } from "@/lib/format";
import {
  clearSessionTokens,
  loadSecurePreference,
  loadSessionTokens,
  saveSecurePreference,
  saveSessionTokens,
  TOKEN_STORAGE_KEYS,
} from "@/lib/secure-store";

WebBrowser.maybeCompleteAuthSession();

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

export interface AuthContextValue {
  readonly status: AuthStatus;
  readonly user: UserProfileResponse | null;
  readonly locale: Locale;
  readonly error: string | null;
  readonly signInWithOAuth: (provider: OAuthProvider) => Promise<boolean>;
  readonly signOut: () => Promise<void>;
  readonly setLocale: (next: Locale) => Promise<void>;
  readonly refreshProfile: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuthState(): AuthContextValue {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<UserProfileResponse | null>(null);
  const [locale, setLocaleState] = useState<Locale>(DEFAULT_LOCALE);
  const [error, setError] = useState<string | null>(null);

  const refreshProfile = useCallback(async () => {
    const profile = await apiClient.getMe();
    setUser(profile);
    if (profile.locale === "th" || profile.locale === "en") {
      setLocaleState(profile.locale);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const savedLocale = await loadSecurePreference(TOKEN_STORAGE_KEYS.LOCALE);
      if (!cancelled && (savedLocale === "th" || savedLocale === "en")) {
        setLocaleState(savedLocale);
      }
      const session = await loadSessionTokens();
      if (!session) {
        if (!cancelled) setStatus("unauthenticated");
        return;
      }
      try {
        const profile = await apiClient.getMe();
        if (!cancelled) {
          setUser(profile);
          setStatus("authenticated");
        }
      } catch {
        await clearSessionTokens();
        if (!cancelled) setStatus("unauthenticated");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const signInWithOAuth = useCallback(async (provider: OAuthProvider): Promise<boolean> => {
    setError(null);
    try {
      const redirectUri = AuthSession.makeRedirectUri({ scheme: "manus", path: "auth/callback" });
      const state = Crypto.randomUUID();
      const verifierBytes = Crypto.getRandomBytes(32);
      const codeVerifier = Array.from(verifierBytes, (b) => b.toString(16).padStart(2, "0")).join("");
      const codeChallenge = await Crypto.digestStringAsync(
        Crypto.CryptoDigestAlgorithm.SHA256,
        codeVerifier,
        { encoding: Crypto.CryptoEncoding.BASE64 },
      );

      const authUrl =
        `${getApiBaseUrl()}/v1/auth/oauth/${encodeURIComponent(provider)}/authorize` +
        `?redirect_uri=${encodeURIComponent(redirectUri)}` +
        `&state=${encodeURIComponent(state)}` +
        `&code_challenge=${encodeURIComponent(codeChallenge.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""))}` +
        `&code_challenge_method=S256`;

      const result = await WebBrowser.openAuthSessionAsync(authUrl, redirectUri);
      if (result.type !== "success" || !result.url) return false;

      const parsed = new URL(result.url);
      const code = parsed.searchParams.get("code");
      const returnedState = parsed.searchParams.get("state");
      if (!code || returnedState !== state) {
        setError("OAuth state mismatch");
        return false;
      }

      const tokenRes = await apiClient.oauthCallback(provider, {
        code,
        state,
        code_verifier: codeVerifier,
      });
      await saveSessionTokens({
        accessToken: tokenRes.access_token,
        expiresInSeconds: tokenRes.expires_in,
      });
      await refreshProfile();
      setStatus("authenticated");
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : "OAuth sign-in failed");
      return false;
    }
  }, [refreshProfile]);

  const signOut = useCallback(async () => {
    await apiClient.logout().catch(() => clearSessionTokens());
    setUser(null);
    setStatus("unauthenticated");
  }, []);

  const setLocale = useCallback(async (next: Locale) => {
    setLocaleState(next);
    await saveSecurePreference(TOKEN_STORAGE_KEYS.LOCALE, next);
    if (status === "authenticated") {
      await apiClient.updateMe({ locale: next }).catch(() => undefined);
    }
  }, [status]);

  return { status, user, locale, error, signInWithOAuth, signOut, setLocale, refreshProfile };
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthContext.Provider");
  }
  return ctx;
}
