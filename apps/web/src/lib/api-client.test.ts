/**
 * Unit tests for ApiClient REST requests, single-flight 401 refresh, and error normalization.
 *
 * Purpose: Verify Bearer header propagation, concurrent 401 coalescing, double-401 logout, and
 * normalized ErrorResponse / network error handling with mocked fetch.
 */

import type { ErrorResponse, Page, TaskResponse, TaskSummary, UserProfileResponse } from "@agent/contracts";
import { describe, expect, it, vi } from "vitest";

import { ApiClientError, createApiClient, isApiClientError } from "./api-client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function makeProfile(overrides: Partial<UserProfileResponse> = {}): UserProfileResponse {
  return {
    id: "01JUSER000000000000000001",
    email: "user@example.com",
    name: "Somchai",
    locale: "th",
    plan: "pro",
    created_at: "2026-11-13T00:00:00Z",
    ...overrides,
  };
}

describe("ApiClient", () => {
  it("sends Bearer auth, credentials include, and JSON payloads on typed requests", async () => {
    const profile = makeProfile();
    const task: TaskResponse = {
      id: "01JTASK000000000000000001",
      user_id: profile.id,
      title: "สรุปรายงาน",
      prompt: "สรุปข้อมูลการขาย",
      mode: "fast",
      status: "queued",
      budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
      spent_usd: "0.00",
      sandbox_id: null,
      created_at: "2026-11-13T00:00:00Z",
      finished_at: null,
    };

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(profile))
      .mockResolvedValueOnce(jsonResponse(task, 201));

    const client = createApiClient({
      baseUrl: "http://api.local/",
      fetchImpl: fetchMock,
      getToken: () => "tok-1",
    });

    expect(await client.getMe()).toEqual(profile);
    expect(await client.createTask({ prompt: "สรุปข้อมูลการขาย", mode: "fast" })).toEqual(task);

    const firstCall = fetchMock.mock.calls[0];
    expect(firstCall?.[0]).toBe("http://api.local/v1/me");
    expect(firstCall?.[1]?.credentials).toBe("include");
    expect(new Headers(firstCall?.[1]?.headers).get("Authorization")).toBe("Bearer tok-1");

    const secondCall = fetchMock.mock.calls[1];
    expect(secondCall?.[0]).toBe("http://api.local/v1/tasks");
    expect(secondCall?.[1]?.method).toBe("POST");
    expect(new Headers(secondCall?.[1]?.headers).get("Content-Type")).toBe("application/json");
    expect(secondCall?.[1]?.body).toBe(JSON.stringify({ prompt: "สรุปข้อมูลการขาย", mode: "fast" }));
  });

  it("refreshes once on 401 and retries the original request with the new token", async () => {
    let token: string | null = "expired-tok";
    const setToken = vi.fn((next: string | null) => {
      token = next;
    });
    const onClearSession = vi.fn();
    const expiredErr: ErrorResponse = {
      code: "AUTH_TOKEN_EXPIRED",
      message: "Token expired",
      retryable: true,
    };
    const profile = makeProfile();

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(expiredErr, 401))
      .mockResolvedValueOnce(jsonResponse({ access_token: "fresh-tok", token_type: "bearer", expires_in: 900 }))
      .mockResolvedValueOnce(jsonResponse(profile));

    const client = createApiClient({
      baseUrl: "http://api.local",
      fetchImpl: fetchMock,
      getToken: () => token,
      setToken,
      onClearSession,
    });

    const result = await client.getMe();
    expect(result).toEqual(profile);
    expect(setToken).toHaveBeenCalledWith("fresh-tok", 900);
    expect(onClearSession).not.toHaveBeenCalled();
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[1]?.[0]).toBe("http://api.local/v1/auth/refresh");
    expect(new Headers(fetchMock.mock.calls[2]?.[1]?.headers).get("Authorization")).toBe("Bearer fresh-tok");
  });

  it("coalesces concurrent 401 responses into a single refresh request", async () => {
    let token: string | null = "old-tok";
    const profile = makeProfile();
    const listPage: Page<TaskSummary> = { items: [], next_cursor: null, has_more: false };

    let meAttempts = 0;
    let listAttempts = 0;
    let refreshCalls = 0;

    const fetchMock = vi.fn<typeof fetch>(async (input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/v1/auth/refresh")) {
        refreshCalls += 1;
        await Promise.resolve();
        return jsonResponse({ access_token: "coalesced-tok", token_type: "bearer", expires_in: 900 });
      }
      if (url.endsWith("/v1/me")) {
        meAttempts += 1;
        return meAttempts === 1 ? jsonResponse({ code: "AUTH_TOKEN_EXPIRED", message: "Expired", retryable: true }, 401) : jsonResponse(profile);
      }
      listAttempts += 1;
      return listAttempts === 1 ? jsonResponse({ code: "AUTH_TOKEN_EXPIRED", message: "Expired", retryable: true }, 401) : jsonResponse(listPage);
    });

    const client = createApiClient({
      baseUrl: "http://api.local",
      fetchImpl: fetchMock,
      getToken: () => token,
      setToken: (next) => {
        token = next;
      },
    });

    const [meRes, listRes] = await Promise.all([client.getMe(), client.listTasks({ limit: 10 })]);
    expect(meRes).toEqual(profile);
    expect(listRes).toEqual(listPage);
    expect(refreshCalls).toBe(1);
    expect(meAttempts).toBe(2);
    expect(listAttempts).toBe(2);
  });

  it("clears session and invokes onAuthFailure when refresh fails on 401", async () => {
    const onClearSession = vi.fn();
    const onAuthFailure = vi.fn();
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse({ code: "AUTH_TOKEN_EXPIRED", message: "Expired", retryable: true }, 401))
      .mockResolvedValueOnce(jsonResponse({ code: "AUTH_UNAUTHORIZED", message: "Refresh invalid", retryable: false }, 401));

    const client = createApiClient({
      baseUrl: "http://api.local",
      fetchImpl: fetchMock,
      getToken: () => "bad-tok",
      onClearSession,
      onAuthFailure,
    });

    let caught: unknown;
    try {
      await client.getMe();
    } catch (err) {
      caught = err;
    }

    expect(isApiClientError(caught)).toBe(true);
    expect((caught as ApiClientError).status).toBe(401);
    expect((caught as ApiClientError).code).toBe("AUTH_UNAUTHORIZED");
    expect(onClearSession).toHaveBeenCalledTimes(1);
    expect(onAuthFailure).toHaveBeenCalledTimes(1);
  });

  it("does not loop and clears session on double-401 after refresh succeeds", async () => {
    const onClearSession = vi.fn();
    const onAuthFailure = vi.fn();
    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse({ code: "AUTH_TOKEN_EXPIRED", message: "Expired", retryable: true }, 401))
      .mockResolvedValueOnce(jsonResponse({ access_token: "still-bad", token_type: "bearer", expires_in: 900 }))
      .mockResolvedValueOnce(jsonResponse({ code: "AUTH_UNAUTHORIZED", message: "Revoked", retryable: false }, 401));

    const client = createApiClient({
      baseUrl: "http://api.local",
      fetchImpl: fetchMock,
      getToken: () => "tok",
      setToken: vi.fn(),
      onClearSession,
      onAuthFailure,
    });

    await expect(client.getMe()).rejects.toMatchObject({ status: 401, code: "AUTH_UNAUTHORIZED" });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(onClearSession).toHaveBeenCalledTimes(1);
    expect(onAuthFailure).toHaveBeenCalledTimes(1);
  });

  it("normalizes ErrorResponse JSON, non-JSON 502 responses, and network rejections", async () => {
    const validationBody: ErrorResponse = {
      code: "VALIDATION_ERROR",
      message: "Prompt too long",
      retryable: false,
      hint: "Shorten prompt",
      request_id: "req-123",
      details: { field: "prompt" },
    };

    const fetchMock = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse(validationBody, 422))
      .mockResolvedValueOnce(new Response("Bad Gateway", { status: 502 }))
      .mockRejectedValueOnce(new TypeError("Failed to fetch"));

    const client = createApiClient({ baseUrl: "http://api.local", fetchImpl: fetchMock });

    await expect(client.createTask({ prompt: "x" })).rejects.toMatchObject({
      status: 422,
      code: "VALIDATION_ERROR",
      message: "Prompt too long",
      retryable: false,
      hint: "Shorten prompt",
      requestId: "req-123",
      details: { field: "prompt" },
    });

    await expect(client.health()).rejects.toMatchObject({
      status: 502,
      code: "INTERNAL_ERROR",
      message: "Bad Gateway",
      retryable: true,
    });

    await expect(client.ready()).rejects.toThrow("Failed to fetch");
  });
});
