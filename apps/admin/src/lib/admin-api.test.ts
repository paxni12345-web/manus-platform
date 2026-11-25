import { describe, expect, it, vi } from "vitest";
import { AdminApiClient, AdminApiError } from "./admin-api";

describe("AdminApiClient", () => {
  it("throws AdminApiError with 403 status and code on forbidden response", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          code: "AUTH_FORBIDDEN",
          message: "Admin role required",
          retryable: false,
        }),
        { status: 403, headers: { "Content-Type": "application/json" } },
      ),
    );

    const client = new AdminApiClient("http://localhost:8000", mockFetch as unknown as typeof fetch);

    await expect(client.getOverview()).rejects.toMatchObject({
      name: "AdminApiError",
      status: 403,
      code: "AUTH_FORBIDDEN",
      message: "Admin role required",
      retryable: false,
    });

    try {
      await client.getOverview();
    } catch (err) {
      expect(err).toBeInstanceOf(AdminApiError);
    }
  });

  it("sends credentials and parses JSON on success", async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          running_tasks: 12,
          queued_tasks: 3,
          active_sandboxes: 8,
          cost_today_usd: "14.25",
          error_rate_percent: 1.2,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    const client = new AdminApiClient("", mockFetch as unknown as typeof fetch);
    const data = await client.getOverview();

    expect(data.running_tasks).toBe(12);
    expect(mockFetch).toHaveBeenCalledWith(
      "/v1/admin/overview",
      expect.objectContaining({ credentials: "include" }),
    );
  });
});
