/**
 * Authentication card combining brand header, localized error banner, dev notice, and OAuth buttons.
 *
 * Purpose: Render accessible login and signup entry UI with Thai-default localization and OAuth actions.
 * Constraints: Zero `any`, localized error mapping without HTML injection, < 160 LOC.
 */

"use client";

import type { OAuthProvider } from "@agent/contracts";
import { clsx } from "clsx";
import { AlertCircle, Bot, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { OAuthButtons } from "@/components/auth/OAuthButtons";
import type { Locale } from "@/i18n/config";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export type AuthFormMode = "login" | "signup";

export interface LoginFormProps {
  readonly mode?: AuthFormMode;
  readonly error?: string | null;
  readonly redirectTo?: string;
  readonly apiBaseUrl?: string;
  readonly showDevBypassNotice?: boolean;
  readonly locale?: Locale;
  readonly onNavigate?: (url: string, provider: OAuthProvider) => void;
  readonly className?: string;
}

const KNOWN_AUTH_ERROR_KEYS: Readonly<Record<string, string>> = {
  oauth_failed: "auth.errors.oauth_failed",
  state_mismatch: "auth.errors.state_mismatch",
  access_denied: "auth.errors.access_denied",
  unknown: "auth.errors.unknown",
  session_expired: "auth.sessionExpired",
  unauthorized: "auth.unauthorized",
};

function resolveAuthErrorMessage(error: string | null | undefined, locale: Locale): string | null {
  if (!error || !error.trim()) return null;
  const trimmed = error.trim();
  const translationKey = KNOWN_AUTH_ERROR_KEYS[trimmed];
  return translationKey ? t(translationKey, locale) : trimmed;
}

/** Centered sign-in / sign-up card with localized error banner and Google/GitHub OAuth actions. */
export function LoginForm({
  mode = "login",
  error = null,
  redirectTo,
  apiBaseUrl,
  showDevBypassNotice = false,
  locale: localeProp,
  onNavigate,
  className,
}: LoginFormProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const locale = localeProp ?? storeLocale;
  const [clientError, setClientError] = useState<string | null>(null);

  const errorMessage = clientError ?? resolveAuthErrorMessage(error, locale);
  const heading =
    mode === "signup"
      ? locale === "en"
        ? "Create your Manus Platform account"
        : "สร้างบัญชี Manus Platform"
      : t("auth.title", locale);

  return (
    <div
      className={clsx(
        "w-full max-w-md rounded-xl border border-border bg-surface p-6 shadow-md sm:p-8",
        className,
      )}
    >
      <div className="mb-6 flex flex-col items-center text-center">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-primary/10 text-primary">
          <Bot className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="text-xl font-semibold text-text sm:text-2xl">{heading}</h1>
        <p className="mt-2 text-sm text-text-muted">{t("auth.subtitle", locale)}</p>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="mb-5 flex items-start gap-2.5 rounded-lg border border-danger/40 bg-danger/10 px-3.5 py-3 text-sm text-danger"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{errorMessage}</span>
        </div>
      )}

      {showDevBypassNotice && (
        <div
          role="status"
          className="mb-5 flex items-start gap-2.5 rounded-lg border border-warning/40 bg-warning/10 px-3.5 py-2.5 text-xs text-warning"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{t("auth.devBypassNotice", locale)}</span>
        </div>
      )}

      <OAuthButtons
        redirectTo={redirectTo}
        apiBaseUrl={apiBaseUrl}
        locale={locale}
        onNavigate={onNavigate}
        onError={() => setClientError(t("auth.errors.unknown", locale))}
      />

      <p className="mt-6 text-center text-xs text-text-muted">
        {mode === "signup" ? (
          <Link
            href={redirectTo ? `/login?next=${encodeURIComponent(redirectTo)}` : "/login"}
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            {locale === "en" ? "Already have an account? Sign in" : "มีบัญชีอยู่แล้ว? เข้าสู่ระบบ"}
          </Link>
        ) : (
          <Link
            href={redirectTo ? `/signup?next=${encodeURIComponent(redirectTo)}` : "/signup"}
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            {locale === "en" ? "New to Manus Platform? Create an account" : "ผู้ใช้ใหม่? สร้างบัญชีด้วย OAuth"}
          </Link>
        )}
      </p>
    </div>
  );
}
