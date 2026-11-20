/**
 * Next.js Route Handler exchanging OAuth authorization codes for httpOnly session cookies.
 *
 * Purpose: Verify CSRF state, forward code/PKCE verifier to FastAPI /v1/auth/oauth/{provider}/callback,
 * propagate httpOnly session cookies, clear transient PKCE cookies, and redirect safely.
 */

import type { AuthTokenResponse, OAuthCallbackRequest, OAuthProvider } from "@agent/contracts";
import { NextResponse, type NextRequest } from "next/server";

import { SESSION_COOKIE_NAMES } from "@/lib/auth";

const TRANSIENT_COOKIES = [
  "manus_oauth_state",
  "manus_oauth_verifier",
  "manus_oauth_provider",
  "manus_oauth_next",
] as const;

function resolveProvider(raw: string | undefined): OAuthProvider | null {
  return raw === "google" || raw === "github" ? raw : null;
}

function sanitizeRedirectPath(raw: string | undefined): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//") || raw.startsWith("/\\")) {
    return "/";
  }
  return raw;
}

function redirectToLoginError(request: NextRequest, errorCode: string): NextResponse {
  const loginUrl = new URL("/login", request.url);
  loginUrl.searchParams.set("error", errorCode);
  const response = NextResponse.redirect(loginUrl);
  for (const name of TRANSIENT_COOKIES) {
    response.cookies.delete(name);
  }
  return response;
}

function getSetCookies(headers: Headers): string[] {
  const extended = headers as Headers & { getSetCookie?: () => string[] };
  if (typeof extended.getSetCookie === "function") {
    return extended.getSetCookie();
  }
  const single = headers.get("set-cookie");
  return single ? [single] : [];
}

/** Handle GET /callback from OAuth identity providers and establish an httpOnly session. */
export async function GET(request: NextRequest): Promise<NextResponse> {
  const { searchParams } = request.nextUrl;
  const providerError = searchParams.get("error");
  if (providerError) {
    const mappedError = providerError === "access_denied" ? "access_denied" : "oauth_failed";
    return redirectToLoginError(request, mappedError);
  }

  const code = searchParams.get("code")?.trim() ?? "";
  const state = searchParams.get("state")?.trim() ?? "";
  const expectedState = request.cookies.get("manus_oauth_state")?.value;
  if (!code || !state || (expectedState && expectedState !== state)) {
    return redirectToLoginError(request, expectedState && expectedState !== state ? "state_mismatch" : "oauth_failed");
  }

  const provider = resolveProvider(
    searchParams.get("provider") ?? request.cookies.get("manus_oauth_provider")?.value,
  );
  if (!provider) {
    return redirectToLoginError(request, "oauth_failed");
  }

  const codeVerifier = request.cookies.get("manus_oauth_verifier")?.value ?? "";
  const apiInternalUrl = (
    process.env.API_INTERNAL_URL ??
    process.env.NEXT_PUBLIC_API_BASE_URL ??
    "http://localhost:8000"
  ).replace(/\/+$/, "");

  const payload: OAuthCallbackRequest = {
    code,
    state,
    code_verifier: codeVerifier,
  };

  try {
    const backendRes = await fetch(`${apiInternalUrl}/v1/auth/oauth/${provider}/callback`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(payload),
      cache: "no-store",
    });

    if (!backendRes.ok) {
      return redirectToLoginError(request, "oauth_failed");
    }

    const tokenData = (await backendRes.json()) as AuthTokenResponse;
    const nextCookie = request.cookies.get("manus_oauth_next")?.value;
    const redirectTarget = sanitizeRedirectPath(searchParams.get("next") ?? nextCookie);
    const response = NextResponse.redirect(new URL(redirectTarget, request.url));

    const upstreamSetCookies = getSetCookies(backendRes.headers);
    for (const cookieHeader of upstreamSetCookies) {
      response.headers.append("set-cookie", cookieHeader);
    }

    const hasSessionCookieFromUpstream = upstreamSetCookies.some((header) =>
      SESSION_COOKIE_NAMES.some((name) => header.startsWith(`${name}=`)),
    );
    if (!hasSessionCookieFromUpstream && tokenData.access_token) {
      response.cookies.set("manus_session", "1", {
        httpOnly: true,
        sameSite: "lax",
        path: "/",
        secure: process.env.NODE_ENV === "production",
        maxAge: tokenData.expires_in > 0 ? tokenData.expires_in : 900,
      });
    }

    for (const name of TRANSIENT_COOKIES) {
      response.cookies.delete(name);
    }
    return response;
  } catch {
    return redirectToLoginError(request, "oauth_failed");
  }
}
