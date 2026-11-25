/**
 * Secure token storage backed by OS Keychain (iOS) / Keystore (Android) via expo-secure-store.
 *
 * Security invariant: Never use AsyncStorage or unencrypted storage for auth tokens.
 */

import * as ExpoSecureStore from "expo-secure-store";

export const TOKEN_STORAGE_KEYS = {
  ACCESS_TOKEN: "manus.auth.access_token",
  REFRESH_TOKEN: "manus.auth.refresh_token",
  EXPIRES_AT: "manus.auth.expires_at",
  LOCALE: "manus.prefs.locale",
  PUSH_TOKEN: "manus.push.expo_token",
} as const;

export interface SecureStoreAdapter {
  getItemAsync(key: string): Promise<string | null>;
  setItemAsync(key: string, value: string, options?: ExpoSecureStore.SecureStoreOptions): Promise<void>;
  deleteItemAsync(key: string): Promise<void>;
}

export interface StoredSession {
  readonly accessToken: string;
  readonly refreshToken: string | null;
  readonly expiresAt: number | null;
}

const SECURE_OPTIONS: ExpoSecureStore.SecureStoreOptions = {
  keychainAccessible: ExpoSecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
};

let adapter: SecureStoreAdapter = ExpoSecureStore;
let memoryAccessToken: string | null = null;

/** Override SecureStore adapter in unit tests. */
export function setSecureStoreAdapter(custom: SecureStoreAdapter): void {
  adapter = custom;
}

/** Reset SecureStore adapter to expo-secure-store default. */
export function resetSecureStoreAdapter(): void {
  adapter = ExpoSecureStore;
}

export function getMemoryAccessToken(): string | null {
  return memoryAccessToken;
}

export function setMemoryAccessToken(token: string | null): void {
  memoryAccessToken = token;
}

export async function saveSessionTokens(params: {
  accessToken: string;
  refreshToken?: string | null;
  expiresInSeconds?: number | null;
}): Promise<void> {
  memoryAccessToken = params.accessToken;
  await adapter.setItemAsync(TOKEN_STORAGE_KEYS.ACCESS_TOKEN, params.accessToken, SECURE_OPTIONS);

  if (params.refreshToken) {
    await adapter.setItemAsync(TOKEN_STORAGE_KEYS.REFRESH_TOKEN, params.refreshToken, SECURE_OPTIONS);
  }
  if (typeof params.expiresInSeconds === "number" && Number.isFinite(params.expiresInSeconds)) {
    const expiresAt = Date.now() + params.expiresInSeconds * 1000;
    await adapter.setItemAsync(TOKEN_STORAGE_KEYS.EXPIRES_AT, String(expiresAt), SECURE_OPTIONS);
  }
}

export async function loadSessionTokens(): Promise<StoredSession | null> {
  const accessToken = await adapter.getItemAsync(TOKEN_STORAGE_KEYS.ACCESS_TOKEN);
  if (!accessToken) {
    memoryAccessToken = null;
    return null;
  }
  const [refreshToken, rawExpires] = await Promise.all([
    adapter.getItemAsync(TOKEN_STORAGE_KEYS.REFRESH_TOKEN),
    adapter.getItemAsync(TOKEN_STORAGE_KEYS.EXPIRES_AT),
  ]);
  const parsedExpires = rawExpires ? Number.parseInt(rawExpires, 10) : Number.NaN;
  memoryAccessToken = accessToken;
  return {
    accessToken,
    refreshToken,
    expiresAt: Number.isFinite(parsedExpires) ? parsedExpires : null,
  };
}

export async function clearSessionTokens(): Promise<void> {
  memoryAccessToken = null;
  await Promise.all([
    adapter.deleteItemAsync(TOKEN_STORAGE_KEYS.ACCESS_TOKEN),
    adapter.deleteItemAsync(TOKEN_STORAGE_KEYS.REFRESH_TOKEN),
    adapter.deleteItemAsync(TOKEN_STORAGE_KEYS.EXPIRES_AT),
  ]);
}

export async function saveSecurePreference(key: string, value: string): Promise<void> {
  await adapter.setItemAsync(key, value, SECURE_OPTIONS);
}

export async function loadSecurePreference(key: string): Promise<string | null> {
  return adapter.getItemAsync(key);
}
