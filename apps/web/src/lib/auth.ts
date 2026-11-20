/**
 * Client-side session and OAuth PKCE helpers.
 *
 * Purpose: Manage short-lived access tokens strictly in memory and build OAuth PKCE parameters.
 * Security invariant: Tokens MUST NEVER be persisted to Web Storage (httpOnly cookies handle refresh).
 */

import type { OAuthProvider } from "@agent/contracts";

export const SESSION_COOKIE_NAMES = [
  "manus_session",
  "manus_access_token",
  "manus_refresh_token",
] as const;

export const AUTH_BROADCAST_CHANNEL = "manus_auth_sync";

export interface SessionSnapshot {
  readonly isAuthenticated: boolean;
  readonly expiresAt: number | null;
}

export interface PkcePair {
  readonly codeVerifier: string;
  readonly codeChallenge: string;
  readonly state: string;
}

type SessionListener = (authenticated: boolean) => void;

let inMemoryAccessToken: string | null = null;
let inMemoryExpiresAtMs: number | null = null;
let pendingPkceVerifier: string | null = null;
let pendingPkceState: string | null = null;
const listeners = new Set<SessionListener>();

function notifyListeners(authenticated: boolean): void {
  for (const listener of listeners) {
    listener(authenticated);
  }
}

function broadcastLogout(): void {
  if (typeof BroadcastChannel === "undefined") {
    return;
  }
  try {
    const channel = new BroadcastChannel(AUTH_BROADCAST_CHANNEL);
    channel.postMessage({ type: "logout" });
    channel.close();
  } catch {
    // Ignore environments where BroadcastChannel is restricted.
  }
}

/** Store a short-lived bearer access token in module memory (never Web Storage). */
export function setAccessToken(token: string | null, expiresInSeconds?: number): void {
  inMemoryAccessToken = token && token.trim().length > 0 ? token : null;
  if (inMemoryAccessToken && typeof expiresInSeconds === "number" && expiresInSeconds > 0) {
    inMemoryExpiresAtMs = Date.now() + expiresInSeconds * 1000;
  } else {
    inMemoryExpiresAtMs = null;
  }
  notifyListeners(inMemoryAccessToken !== null);
}

/** Return the active in-memory access token, or null if missing or expired. */
export function getAccessToken(nowMs: number = Date.now()): string | null {
  if (!inMemoryAccessToken) {
    return null;
  }
  if (inMemoryExpiresAtMs !== null && nowMs >= inMemoryExpiresAtMs) {
    inMemoryAccessToken = null;
    inMemoryExpiresAtMs = null;
    notifyListeners(false);
    return null;
  }
  return inMemoryAccessToken;
}

/** Return true if no access token is present or it expires within bufferSeconds. */
export function isTokenExpiringSoon(bufferSeconds = 30, nowMs: number = Date.now()): boolean {
  if (!inMemoryAccessToken) {
    return true;
  }
  if (inMemoryExpiresAtMs === null) {
    return false;
  }
  return nowMs + bufferSeconds * 1000 >= inMemoryExpiresAtMs;
}

/** Clear in-memory auth state and notify listeners / sibling tabs of logout. */
export function clearSession(broadcast = true): void {
  inMemoryAccessToken = null;
  inMemoryExpiresAtMs = null;
  pendingPkceVerifier = null;
  pendingPkceState = null;
  notifyListeners(false);
  if (broadcast) {
    broadcastLogout();
  }
}

/** Subscribe to authentication state transitions; returns an unsubscribe callback. */
export function subscribeSessionChange(listener: SessionListener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** Return non-secret authentication status snapshot for UI guards. */
export function getSessionSnapshot(nowMs: number = Date.now()): SessionSnapshot {
  const token = getAccessToken(nowMs);
  return {
    isAuthenticated: token !== null,
    expiresAt: inMemoryExpiresAtMs,
  };
}

function toBase64Url(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

/** Generate cryptographically random PKCE verifier, S256 challenge, and CSRF state. */
export async function generatePkcePair(): Promise<PkcePair> {
  const verifierBytes = new Uint8Array(32);
  const stateBytes = new Uint8Array(16);
  crypto.getRandomValues(verifierBytes);
  crypto.getRandomValues(stateBytes);

  const codeVerifier = toBase64Url(verifierBytes);
  const state = toBase64Url(stateBytes);
  const encoded = new TextEncoder().encode(codeVerifier);
  const digest = await crypto.subtle.digest("SHA-256", encoded);
  const codeChallenge = toBase64Url(new Uint8Array(digest));

  pendingPkceVerifier = codeVerifier;
  pendingPkceState = state;
  return { codeVerifier, codeChallenge, state };
}

/** Consume and validate in-memory PKCE verifier when handling OAuth callback. */
export function consumePendingPkceVerifier(returnedState: string): string | null {
  if (!pendingPkceVerifier || !pendingPkceState || returnedState !== pendingPkceState) {
    return null;
  }
  const verifier = pendingPkceVerifier;
  pendingPkceVerifier = null;
  pendingPkceState = null;
  return verifier;
}

/** Build OAuth authorization initiation URL routed through the FastAPI backend. */
export function buildOAuthAuthorizationUrl(
  provider: OAuthProvider,
  options: {
    apiBaseUrl?: string;
    redirectTo?: string;
    codeChallenge?: string;
    state?: string;
  } = {},
): string {
  const base = (
    options.apiBaseUrl ??
    process.env.NEXT_PUBLIC_API_BASE_URL ??
    "http://localhost:8000"
  ).replace(/\/+$/, "");
  const url = new URL(`${base}/v1/auth/oauth/${provider}/authorize`);
  if (options.redirectTo && options.redirectTo.startsWith("/") && !options.redirectTo.startsWith("//")) {
    url.searchParams.set("next", options.redirectTo);
  }
  if (options.codeChallenge) {
    url.searchParams.set("code_challenge", options.codeChallenge);
    url.searchParams.set("code_challenge_method", "S256");
  }
  if (options.state) {
    url.searchParams.set("state", options.state);
  }
  return url.toString();
}
