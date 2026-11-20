/**
 * Next.js edge middleware for session protection and Thai/English locale negotiation.
 *
 * Purpose: Redirect unauthenticated requests on protected routes to /login and persist default "th" locale.
 * Security: Enforces safe relative redirect targets and honors dev-bypass ONLY outside production.
 */

import { NextResponse, type NextRequest } from "next/server";

import { LOCALE_COOKIE_NAME, isLocale, resolvePreferredLocale } from "@/i18n/config";
import { SESSION_COOKIE_NAMES } from "@/lib/auth";

const PUBLIC_EXACT_PATHS = new Set<string>([
  "/login",
  "/signup",
  "/callback",
  "/healthz",
  "/readyz",
]);

const PUBLIC_PREFIXES = ["/share/", "/api/", "/v1/", "/_next/"] as const;

/** Determine whether a request pathname can be accessed without an active session cookie. */
export function isPublicPath(pathname: string): boolean {
  if (PUBLIC_EXACT_PATHS.has(pathname)) {
    return true;
  }
  return PUBLIC_PREFIXES.some((prefix) => pathname.startsWith(prefix));
}

/** Validate post-login redirect paths to prevent open-redirect vulnerabilities. */
export function sanitizeRedirectTarget(pathname: string, search: string): string {
  const candidate = `${pathname}${search}`;
  if (!candidate.startsWith("/") || candidate.startsWith("//") || candidate.startsWith("/\\")) {
    return "/";
  }
  return candidate;
}

/** Check whether any recognized auth session cookie is present and non-empty. */
export function hasSessionCookie(request: NextRequest): boolean {
  return SESSION_COOKIE_NAMES.some((cookieName) => {
    const value = request.cookies.get(cookieName)?.value;
    return typeof value === "string" && value.trim().length > 0;
  });
}

function isDevBypassActive(): boolean {
  return (
    process.env.NODE_ENV !== "production" &&
    process.env.DEV_SINGLE_USER_BYPASS === "true"
  );
}

/** Next.js middleware entrypoint handling auth redirects and locale cookie/header propagation. */
export function middleware(request: NextRequest): NextResponse {
  const { pathname, search } = request.nextUrl;
  const cookieLocale = request.cookies.get(LOCALE_COOKIE_NAME)?.value;
  const locale = resolvePreferredLocale(request.headers.get("accept-language"), cookieLocale);

  const authenticated = hasSessionCookie(request) || isDevBypassActive();

  if (!authenticated && !isPublicPath(pathname)) {
    const loginUrl = new URL("/login", request.url);
    const safeNext = sanitizeRedirectTarget(pathname, search);
    if (safeNext !== "/") {
      loginUrl.searchParams.set("next", safeNext);
    }
    const redirectResponse = NextResponse.redirect(loginUrl);
    if (!isLocale(cookieLocale)) {
      redirectResponse.cookies.set(LOCALE_COOKIE_NAME, locale, {
        path: "/",
        sameSite: "lax",
        maxAge: 60 * 60 * 24 * 365,
      });
    }
    return redirectResponse;
  }

  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-locale", locale);

  const response = NextResponse.next({
    request: { headers: requestHeaders },
  });

  if (!isLocale(cookieLocale)) {
    response.cookies.set(LOCALE_COOKIE_NAME, locale, {
      path: "/",
      sameSite: "lax",
      maxAge: 60 * 60 * 24 * 365,
    });
  }

  return response;
}

export const config = {
  matcher: [
    "/((?!_next/static|_next/image|favicon\\.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico)$).*)",
  ],
};
