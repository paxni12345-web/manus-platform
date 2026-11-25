import { describe, expect, it, vi } from "vitest";

vi.mock("expo-secure-store", () => ({
  WHEN_UNLOCKED_THIS_DEVICE_ONLY: 6,
  getItemAsync: vi.fn(),
  setItemAsync: vi.fn(),
  deleteItemAsync: vi.fn(),
}));

import { createApiClient, isApiClientError } from "./api-client";

describe("api-client", () => {
  it("performs single-flight refresh on concurrent 401 responses", async () => {
    let token: string | null = "expired_token";
    let refreshCalls = 0;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/v1/auth/refresh")) {
        refreshCalls += 1;
        await new Promise((r) => setTimeout(r, 10));
        return new Response(
          JSON.stringify({ access_token: "fresh_token", token_type: "bearer", expires_in: 3600 }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      const auth = new Headers(init?.headers).get("Authorization");
      if (auth === "Bearer expired_token") {
        return new Response(
          JSON.stringify({ code: "AUTH_TOKEN_EXPIRED", message: "Expired", retryable: true }),
          { status: 401, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({ ok: true, url }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    const client = createApiClient({
      baseUrl: "https://api.example.com",
      fetchImpl: fetchMock as unknown as typeof fetch,
      getToken: () => token,
      setToken: (next) => {
        token = next;
      },
      onClearSession: () => {
        token = null;
      },
    });

    const [a, b] = await Promise.all([
      client.request<{ ok: boolean }>("/v1/me"),
      client.request<{ ok: boolean }>("/v1/tasks"),
    ]);

    expect(a.ok).toBe(true);
    expect(b.ok).toBe(true);
    expect(refreshCalls).toBe(1);
    expect(token).toBe("fresh_token");
  });

  it("clears session and notifies onAuthFailure when refresh fails", async () => {
    let token: string | null = "expired_token";
    const onClearSession = vi.fn();
    const onAuthFailure = vi.fn();

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/v1/auth/refresh")) {
        return new Response(
          JSON.stringify({ code: "AUTH_UNAUTHORIZED", message: "Invalid refresh", retryable: false }),
          { status: 401 },
        );
      }
      return new Response("Unauthorized", { status: 401 });
    });

    const client = createApiClient({
      baseUrl: "https://api.example.com",
      fetchImpl: fetchMock as unknown as typeof fetch,
      getToken: () => token,
      setToken: (next) => {
        token = next;
      },
      onClearSession,
      onAuthFailure,
    });

    await expect(client.getMe()).rejects.toSatisfy((err: unknown) => isApiClientError(err) && err.status === 401);
    expect(onClearSession).toHaveBeenCalledTimes(1);
    expect(onAuthFailure).toHaveBeenCalledTimes(1);
  });
});
