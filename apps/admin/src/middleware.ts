/**
 * Next.js edge middleware for Admin Console access control.
 *
 * Security:
 * - Enforces optional IP allowlist (`ADMIN_IP_ALLOWLIST`).
 * - Requires a valid session cookie with `role === "admin"`; otherwise returns 404
 *   so non-admins cannot discover admin routes.
 */

import { NextResponse, type NextRequest } from "next/server";
import { ADMIN_SESSION_COOKIES, isIpAllowed, parseAdminSessionToken } from "./lib/auth";

function extractClientIp(request: NextRequest): string | null {
  const forwarded = request.headers.get("x-forwarded-for");
  if (forwarded) {
    const first = forwarded.split(",")[0]?.trim();
    if (first) return first;
  }
  const realIp = request.headers.get("x-real-ip")?.trim();
  return realIp || null;
}

function getAdminSessionFromRequest(request: NextRequest) {
  for (const cookieName of ADMIN_SESSION_COOKIES) {
    const value = request.cookies.get(cookieName)?.value;
    const session = parseAdminSessionToken(value);
    if (session) {
      return session;
    }
  }
  return null;
}

export function middleware(request: NextRequest): NextResponse {
  const { pathname } = request.nextUrl;

  if (pathname.startsWith("/_next/") || pathname === "/favicon.ico") {
    return NextResponse.next();
  }

  const allowlist = process.env.ADMIN_IP_ALLOWLIST;
  if (allowlist && allowlist.trim().length > 0) {
    const clientIp = extractClientIp(request);
    if (!isIpAllowed(clientIp, allowlist)) {
      return new NextResponse("Not Found", { status: 404 });
    }
  }

  const session = getAdminSessionFromRequest(request);
  if (!session) {
    return new NextResponse("Not Found", { status: 404 });
  }

  const headers = new Headers(request.headers);
  headers.set("x-admin-user-id", session.userId);

  const response = NextResponse.next({ request: { headers } });
  response.headers.set("X-Robots-Tag", "noindex, nofollow, noarchive");
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
