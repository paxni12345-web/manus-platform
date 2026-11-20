/**
 * Next.js OAuth signup route page onboarding new users via Google or GitHub PKCE sign-in.
 *
 * Purpose: Negotiate Thai-default locale, sanitize redirect target, and render LoginForm in signup mode.
 * Constraints: Zero `any`, Server Component reading async Next 15 searchParams/cookies/headers, < 60 LOC.
 */

import type { Metadata } from "next";
import { cookies, headers } from "next/headers";

import { LoginForm } from "@/components/auth/LoginForm";
import { LOCALE_COOKIE_NAME, resolvePreferredLocale } from "@/i18n/config";

export const metadata: Metadata = {
  title: "Sign up",
};

interface AuthSearchParamsPageProps {
  readonly searchParams: Promise<Record<string, string | string[] | undefined>>;
}

function readParam(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function sanitizeNext(nextPath: string | undefined): string | undefined {
  if (!nextPath || !nextPath.startsWith("/") || nextPath.startsWith("//") || nextPath.startsWith("/\\")) {
    return undefined;
  }
  return nextPath;
}

/** OAuth sign-up page resolving request locale and safe post-login redirect target. */
export default async function SignupPage({ searchParams }: AuthSearchParamsPageProps) {
  const [params, cookieStore, headerStore] = await Promise.all([
    searchParams,
    cookies(),
    headers(),
  ]);
  const locale = resolvePreferredLocale(
    headerStore.get("accept-language"),
    cookieStore.get(LOCALE_COOKIE_NAME)?.value,
  );
  const error = readParam(params.error) ?? null;
  const nextPath = sanitizeNext(readParam(params.next));
  const showDevBypassNotice =
    process.env.NODE_ENV !== "production" && process.env.DEV_SINGLE_USER_BYPASS === "true";

  return (
    <section className="flex min-h-screen items-center justify-center bg-bg px-4 py-12">
      <LoginForm
        mode="signup"
        error={error}
        redirectTo={nextPath}
        locale={locale}
        showDevBypassNotice={showDevBypassNotice}
      />
    </section>
  );
}
