/**
 * E2E spec verifying connector catalog, mocked OAuth2 connect flow, and account disconnect.
 *
 * Purpose: Assert /connectors and /connectors/[id] render, complete mocked OAuth callback, and revoke accounts.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 280 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, POST, DELETE, OPTIONS",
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

test.describe("Connectors OAuth Flow", () => {
  test("lists connectors, completes mocked OAuth2 connect, and revokes account", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    let connected = false;
    const connectorSpec = {
      id: "google_drive",
      name: "Google Drive",
      auth_type: "oauth2",
      scopes: ["drive.readonly", "drive.file"],
      description: "Read and export files from Google Drive",
    };

    await page.route(/\/(?:api\/)?v1\/connectors(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, { items: [connectorSpec] });
    });

    await page.route(/\/(?:api\/)?v1\/connectors\/accounts(?:\?.*)?$/, async (route) => {
      const items = connected
        ? [
            {
              id: "acc-gdrive-1",
              connector_id: "google_drive",
              status: "active",
              account_label: "user@example.com",
              scopes: ["drive.readonly"],
              created_at: "2026-11-20T08:00:00Z",
            },
          ]
        : [];
      await replyJson(route, baseUrl, { items });
    });

    await page.route(/\/(?:api\/)?v1\/connectors\/google_drive\/connect(?:\?.*)?$/, async (route) => {
      const callbackUrl = new URL("/v1/connectors/oauth/callback", baseUrl);
      callbackUrl.searchParams.set("code", "mock-connector-code");
      callbackUrl.searchParams.set("state", "mock-state-123");
      await replyJson(route, baseUrl, {
        authorize_url: callbackUrl.toString(),
        state: "mock-state-123",
      });
    });

    await page.route(/\/(?:api\/)?v1\/connectors\/oauth\/callback(?:\?.*)?$/, async (route) => {
      connected = true;
      await route.fulfill({
        status: 200,
        contentType: "text/html",
        body: '<!doctype html><html><body><script>window.location.replace("/connectors");</script></body></html>',
      });
    });

    await page.route(/\/(?:api\/)?v1\/connectors\/accounts\/acc-gdrive-1$/, async (route) => {
      if (route.request().method() === "DELETE") {
        connected = false;
        await replyJson(route, baseUrl, { deleted: true });
        return;
      }
      await replyJson(route, baseUrl, { id: "acc-gdrive-1", status: "active" });
    });

    await page.goto("/connectors");
    await expect(page.getByText("Google Drive").first()).toBeVisible();

    const connectBtn = page.getByRole("button", { name: /connect|เชื่อมต่อ/i }).first();
    await connectBtn.click();

    await page.waitForURL(/\/connectors/);
    await expect(page.getByText("user@example.com")).toBeVisible();

    const disconnectBtn = page.getByRole("button", { name: /disconnect|revoke|ยกเลิกการเชื่อมต่อ/i }).first();
    await disconnectBtn.click();
    await expect(page.getByText("user@example.com")).toHaveCount(0);
  });
});
