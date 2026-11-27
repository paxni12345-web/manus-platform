import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("expo-secure-store", () => ({
  WHEN_UNLOCKED_THIS_DEVICE_ONLY: 6,
  getItemAsync: vi.fn(),
  setItemAsync: vi.fn(),
  deleteItemAsync: vi.fn(),
}));

import {
  clearSessionTokens,
  getMemoryAccessToken,
  loadSessionTokens,
  resetSecureStoreAdapter,
  saveSessionTokens,
  setSecureStoreAdapter,
  TOKEN_STORAGE_KEYS,
  type SecureStoreAdapter,
} from "./secure-store";

describe("secure-store", () => {
  const store = new Map<string, string>();
  const mockAdapter: SecureStoreAdapter = {
    getItemAsync: vi.fn(async (key) => store.get(key) ?? null),
    setItemAsync: vi.fn(async (key, val) => {
      store.set(key, val);
    }),
    deleteItemAsync: vi.fn(async (key) => {
      store.delete(key);
    }),
  };

  beforeEach(() => {
    store.clear();
    vi.clearAllMocks();
    resetSecureStoreAdapter();
    setSecureStoreAdapter(mockAdapter);
  });

  it("stores and restores tokens using SecureStore adapter (never AsyncStorage)", async () => {
    await saveSessionTokens({
      accessToken: "atk_123",
      refreshToken: "rtk_456",
      expiresInSeconds: 3600,
    });

    expect(getMemoryAccessToken()).toBe("atk_123");
    expect(mockAdapter.setItemAsync).toHaveBeenCalledWith(
      TOKEN_STORAGE_KEYS.ACCESS_TOKEN,
      "atk_123",
      expect.any(Object),
    );

    const loaded = await loadSessionTokens();
    expect(loaded?.accessToken).toBe("atk_123");
    expect(loaded?.refreshToken).toBe("rtk_456");
    expect(typeof loaded?.expiresAt).toBe("number");
  });

  it("clears all tokens on logout", async () => {
    await saveSessionTokens({ accessToken: "atk_123", refreshToken: "rtk_456" });
    await clearSessionTokens();

    expect(getMemoryAccessToken()).toBeNull();
    expect(await loadSessionTokens()).toBeNull();
  });

  it("does not reference AsyncStorage anywhere in secure-store.ts", () => {
    const source = readFileSync(resolve(__dirname, "./secure-store.ts"), "utf8");
    const code = source.replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, "");
    expect(code).not.toMatch(/AsyncStorage|@react-native-async-storage/);
    expect(code).toContain("expo-secure-store");
  });
});
