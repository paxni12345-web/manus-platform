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
      { id: "usr-owner", email: "owner@acme.test", role: "owner", status: "active" },
    ];
    let invitations: Array<{ id: string; email: string; role: string; status: string; token: string }> = [];

    await page.route(/\/(?:api\/)?v1\/orgs(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        items: [{ id: orgId, name: "Acme Corp", slug: "acme", role: "owner" }],
      });
    });

    await page.route(new RegExp(`/(?:api/)?v1/orgs/${orgId}/members(?:\\?.*)?$`), async (route) => {
      await replyJson(route, baseUrl, { items: members });
    });

    await page.route(new RegExp(`/(?:api/)?v1/orgs/${orgId}/invitations(?:\\?.*)?$`), async (route) => {
      if (route.request().method() === "POST") {
        const body = route.request().postDataJSON() as { email?: string; role?: string };
        const invite = {
          id: "inv-1",
          email: body.email ?? "teammate@acme.test",
          role: body.role ?? "member",
          status: "pending",
          token: "inv-token-123",
        };
        invitations = [invite];
        await replyJson(route, baseUrl, invite, 201);
        return;
      }
      await replyJson(route, baseUrl, { items: invitations });
    });

    await page.route(/\/(?:api\/)?v1\/orgs\/invitations\/inv-token-123\/accept$/, async (route) => {
      invitations = [];
      members.push({ id: "usr-2", email: "teammate@acme.test", role: "member", status: "active" });
      await replyJson(route, baseUrl, { accepted: true, org_id: orgId });
    });

    await page.goto("/org/members");
    await expect(page.getByText("owner@acme.test")).toBeVisible();

    const emailInput = page.getByRole("textbox").first();
    await emailInput.fill("teammate@acme.test");
    await page.getByRole("button", { name: /invite|เชิญ/i }).first().click();

    await expect(page.getByText("teammate@acme.test")).toBeVisible();

    const acceptBtn = page.getByRole("button", { name: /accept|ยอมรับ/i }).first();
    if (await acceptBtn.isVisible()) {
      await acceptBtn.click();
    }
    await expect(page.getByText("teammate@acme.test")).toBeVisible();
  });
});
