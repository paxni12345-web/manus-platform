/**
 * Admin session and role verification helpers.
 *
 * Security: Strictly requires `role === "admin"` (or `roles` containing `"admin"`).
 * Non-admin or missing sessions are rejected.
 */

export const ADMIN_SESSION_COOKIES = [
  "manus_admin_session",
  "manus_session",
  "admin_session",
] as const;

export interface AdminSession {
  userId: string;
  email: string;
  role: "admin";
  expiresAt?: number;
}

function decodeBase64Url(input: string): string | null {
  try {
    const normalized = input.replace(/-/g, "+").replace(/_/g, "/");
    const pad = normalized.length % 4 === 0 ? "" : "=".repeat(4 - (normalized.length % 4));
    if (typeof atob === "function") {
      return atob(normalized + pad);
    }
    return Buffer.from(normalized + pad, "base64").toString("utf-8");
  } catch {
    return null;
  }
}

/**
 * Parse a session token (JWT-like `header.payload.sig` or base64url JSON)
 * and return an AdminSession only if the role is `"admin"` and not expired.
 */
export function parseAdminSessionToken(token: string | null | undefined): AdminSession | null {
  if (!token || typeof token !== "string") {
    return null;
  }
  const trimmed = token.trim();
  if (!trimmed) {
    return null;
  }

  const parts = trimmed.split(".");
  const rawPayload = parts.length === 3 ? parts[1] : parts[0];
  if (!rawPayload) {
    return null;
  }

  const decoded = decodeBase64Url(rawPayload);
  if (!decoded) {
    return null;
  }

  try {
    const parsed = JSON.parse(decoded) as Record<string, unknown>;
    const role = parsed.role;
    const roles = Array.isArray(parsed.roles) ? parsed.roles : [];
    const isAdmin = role === "admin" || roles.includes("admin");
    if (!isAdmin) {
      return null;
    }

    const exp = typeof parsed.exp === "number" ? parsed.exp : undefined;
    if (exp !== undefined && exp * 1000 <= Date.now()) {
      return null;
    }

    const userId = typeof parsed.sub === "string"
      ? parsed.sub
      : typeof parsed.userId === "string"
        ? parsed.userId
        : "";
    const email = typeof parsed.email === "string" ? parsed.email : "";
    if (!userId) {
      return null;
    }

    return {
      userId,
      email,
      role: "admin",
      ...(exp !== undefined ? { expiresAt: exp } : {}),
    };
  } catch {
    return null;
  }
}

export function isAdminSession(session: AdminSession | null | undefined): session is AdminSession {
  return Boolean(session && session.role === "admin" && session.userId.length > 0);
}

export function isIpAllowed(ip: string | null | undefined, allowlistCsv: string | undefined): boolean {
  const raw = (allowlistCsv ?? "").trim();
  if (!raw) {
    return true;
  }
  if (!ip) {
    return false;
  }
  const normalizedIp = ip.trim();
  const allowed = raw
    .split(",")
    .map((entry) => entry.trim())
    .filter(Boolean);
  return allowed.includes(normalizedIp);
}
