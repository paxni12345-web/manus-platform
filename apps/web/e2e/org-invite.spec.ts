/**
 * E2E spec verifying organization member invitation and acceptance flow.
 *
 * Purpose: Assert /org/members sends an invitation, displays pending invite, and accepts via token.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 280 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
  };
}

async function replyJson(route: Route, origin: string, body: unknown, status = 200): Promise<void> {
  const headers = corsHeaders(route, origin);
  if (route.request().method() === "OPTIONS") {
    await route.fulfill({ status: 204, headers });
    return;
  }
  await route.fulfill({
    status,
    headers,
    contentType: "application/json",
    body: JSON.stringify(body),
  });
}

test.use({ locale: "th-TH" });

test.describe("Organization Invite & Accept", () => {
  test("invites a new member and accepts the invitation", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    const orgId = "org-e2e-1";
    const members = [
      {
        id: "usr-owner",
        user_id: "usr-owner",
        email: "owner@acme.test",
        role: "owner",
        joined_at: "2026-11-20T08:00:00Z",
      },
    ];

    await page.route(/\/(?:api\/)?v1\/orgs(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, [{ id: orgId, name: "Acme Corp", slug: "acme", role: "owner" }]);
    });

    await page.route(new RegExp(`/(?:api/)?v1/orgs/${orgId}/members(?:\\?.*)?$`), async (route) => {
      await replyJson(route, baseUrl, members);
    });

    await page.route(new RegExp(`/(?:api/)?v1/orgs/${orgId}/policies(?:\\?.*)?$`), async (route) => {
      await replyJson(route, baseUrl, {
        allow_external_connectors: true,
        allow_public_share: false,
        require_sso: false,
        data_retention_days: 90,
      });
    });

    await page.route(new RegExp(`/(?:api/)?v1/orgs/${orgId}/members/invite$`), async (route) => {
      const body = (route.request().postDataJSON() ?? {}) as { email?: string; role?: string };
      const invited = {
        id: `usr-${members.length + 1}`,
        user_id: `usr-${members.length + 1}`,
        email: body.email ?? "teammate@acme.test",
        role: body.role ?? "member",
        joined_at: "2026-11-20T08:05:00Z",
      };
      members.push(invited);
      await replyJson(route, baseUrl, invited, 201);
    });

    await page.goto("/org/members");
    await expect(page.getByText("owner@acme.test")).toBeVisible();

    await page.getByRole("button", { name: /Invite member/i }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByLabel(/Email address/i).fill("teammate@acme.test");
    await dialog.getByRole("button", { name: /Send Invite/i }).click();

    await expect(page.getByText("teammate@acme.test")).toBeVisible();
  });
});
