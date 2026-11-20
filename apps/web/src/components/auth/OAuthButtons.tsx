/**
 * Accessible Google and GitHub OAuth sign-in buttons initiating PKCE authorization redirect.
 *
 * Purpose: Generate S256 PKCE + CSRF state cookies and navigate to FastAPI OAuth authorize endpoint.
 * Security invariant: Ephemeral PKCE state/verifier cookies contain no tokens and expire in 10 minutes.
 */

"use client";

import type { OAuthProvider } from "@agent/contracts";
import { clsx } from "clsx";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import type { Locale } from "@/i18n/config";
import { buildOAuthAuthorizationUrl, generatePkcePair } from "@/lib/auth";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface OAuthButtonsProps {
  readonly redirectTo?: string;
  readonly apiBaseUrl?: string;
  readonly locale?: Locale;
  readonly disabled?: boolean;
  readonly loadingProvider?: OAuthProvider | null;
  readonly onNavigate?: (url: string, provider: OAuthProvider) => void;
  readonly onError?: (error: Error) => void;
  readonly className?: string;
}

function sanitizeNextPath(nextPath?: string): string | undefined {
  if (!nextPath || !nextPath.startsWith("/") || nextPath.startsWith("//") || nextPath.startsWith("/\\")) {
    return undefined;
  }
  return nextPath;
}

function setEphemeralOAuthCookie(name: string, value: string): void {
  if (typeof document === "undefined") return;
  document.cookie = `${name}=${encodeURIComponent(value)}; Path=/; Max-Age=600; SameSite=Lax`;
}

function GoogleIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
      <path
        fill="currentColor"
        d="M21.8 12.2c0-.7-.1-1.4-.2-2H12v3.8h5.5c-.2 1.2-1 2.3-2.1 3v2.5h3.4c2-1.8 3-4.5 3-7.3z"
      />
      <path
        fill="currentColor"
        d="M12 22c2.7 0 5-0.9 6.7-2.5l-3.4-2.5c-.9.6-2.1 1-3.3 1-2.5 0-4.7-1.7-5.5-4H3v2.6C4.7 19.9 8.1 22 12 22z"
      />
      <path
        fill="currentColor"
        d="M6.5 14c-.2-.6-.3-1.3-.3-2s.1-1.4.3-2V7.4H3C2.4 8.8 2 10.4 2 12s.4 3.2 1 4.6L6.5 14z"
      />
      <path
        fill="currentColor"
        d="M12 6c1.5 0 2.8.5 3.9 1.5l2.9-2.9C17 3 14.7 2 12 2 8.1 2 4.7 4.1 3 7.4L6.5 10c.8-2.3 3-4 5.5-4z"
      />
    </svg>
  );
}

function GitHubIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4" aria-hidden="true">
      <path
        fill="currentColor"
        fillRule="evenodd"
        clipRule="evenodd"
        d="M12 2C6.48 2 2 6.58 2 12.23c0 4.52 2.87 8.35 6.84 9.7.5.1.68-.22.68-.49v-1.73c-2.78.62-3.37-1.37-3.37-1.37-.45-1.18-1.11-1.5-1.11-1.5-.91-.64.07-.62.07-.62 1 .07 1.53 1.06 1.53 1.06.9 1.57 2.35 1.12 2.92.85.09-.66.35-1.12.63-1.37-2.22-.26-4.56-1.14-4.56-5.07 0-1.12.39-2.03 1.03-2.75-.1-.26-.45-1.3.1-2.71 0 0 .84-.28 2.75 1.05A9.4 9.4 0 0 1 12 6.84c.85 0 1.71.12 2.51.35 1.91-1.33 2.75-1.05 2.75-1.05.55 1.41.2 2.45.1 2.71.64.72 1.03 1.63 1.03 2.75 0 3.94-2.34 4.81-4.57 5.06.36.32.68.94.68 1.9v2.82c0 .27.18.59.69.49A10.22 10.22 0 0 0 22 12.23C22 6.58 17.52 2 12 2z"
      />
    </svg>
  );
}

/** Dual Google and GitHub OAuth sign-in triggers with PKCE challenge generation. */
export function OAuthButtons({
  redirectTo,
  apiBaseUrl,
  locale: localeProp,
  disabled = false,
  loadingProvider: loadingProviderProp = null,
  onNavigate,
  onError,
  className,
}: OAuthButtonsProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;
  const [pendingProvider, setPendingProvider] = useState<OAuthProvider | null>(null);

  const activeProvider = loadingProviderProp ?? pendingProvider;
  const isBusy = disabled || activeProvider !== null;

  const handleOAuthClick = async (provider: OAuthProvider): Promise<void> => {
    if (isBusy) return;
    setPendingProvider(provider);
    try {
      const safeNext = sanitizeNextPath(redirectTo);
      const { codeVerifier, codeChallenge, state } = await generatePkcePair();
      setEphemeralOAuthCookie("manus_oauth_state", state);
      setEphemeralOAuthCookie("manus_oauth_verifier", codeVerifier);
      setEphemeralOAuthCookie("manus_oauth_provider", provider);
      if (safeNext) {
        setEphemeralOAuthCookie("manus_oauth_next", safeNext);
      }

      const authUrl = buildOAuthAuthorizationUrl(provider, {
        apiBaseUrl,
        redirectTo: safeNext,
        codeChallenge,
        state,
      });

      if (onNavigate) {
        onNavigate(authUrl, provider);
      } else if (typeof window !== "undefined") {
        window.location.assign(authUrl);
      }
    } catch (err) {
      setPendingProvider(null);
      const normalized = err instanceof Error ? err : new Error("Failed to start OAuth sign-in");
      onError?.(normalized);
    }
  };

  return (
    <div className={clsx("flex flex-col gap-3", className)}>
      <Button
        type="button"
        variant="outline"
        size="lg"
        data-provider="google"
        loading={activeProvider === "google"}
        disabled={isBusy}
        leftIcon={<GoogleIcon />}
        onClick={() => void handleOAuthClick("google")}
        className="w-full justify-center bg-surface hover:bg-surface-elevated"
      >
        {activeProvider === "google" ? t("auth.signingIn", locale) : t("auth.continueWithGoogle", locale)}
      </Button>

      <Button
        type="button"
        variant="outline"
        size="lg"
        data-provider="github"
        loading={activeProvider === "github"}
        disabled={isBusy}
        leftIcon={<GitHubIcon />}
        onClick={() => void handleOAuthClick("github")}
        className="w-full justify-center bg-surface hover:bg-surface-elevated"
      >
        {activeProvider === "github" ? t("auth.signingIn", locale) : t("auth.continueWithGithub", locale)}
      </Button>
    </div>
  );
}
