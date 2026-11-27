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
    let connectedLabel = "user@example.com";
    const connectorSpec = {
      id: "google_drive",
      name: "Google Drive",
      provider: "google",
      auth_type: "oauth2",
      scopes: ["drive.readonly", "drive.file"],
      description: "Read and export files from Google Drive",
    };

    await page.route(/\/(?:api\/)?v1\/connectors\/catalog(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, [connectorSpec]);
    });

    await page.route(/\/(?:api\/)?v1\/connectors\/accounts(?:\?.*)?$/, async (route) => {
      if (route.request().method() === "POST") {
        const body = (route.request().postDataJSON() ?? {}) as { label?: string };
        connected = true;
        connectedLabel = body.label?.trim() || "user@example.com";
        await replyJson(
          route,
          baseUrl,
          {
            id: "acc-gdrive-1",
            connector_id: "google_drive",
            provider: "google",
            status: "connected",
            label: connectedLabel,
            connected_at: "2026-11-20T08:00:00Z",
          },
          201,
        );
        return;
      }
      const items = connected
        ? [
            {
              id: "acc-gdrive-1",
              connector_id: "google_drive",
              provider: "google",
              status: "connected",
              label: connectedLabel,
              connected_at: "2026-11-20T08:00:00Z",
            },
          ]
        : [];
      await replyJson(route, baseUrl, items);
    });

    await page.route(/\/(?:api\/)?v1\/mcp\/servers(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, []);
    });

    await page.route(/\/(?:api\/)?v1\/connectors\/accounts\/acc-gdrive-1$/, async (route) => {
      if (route.request().method() === "DELETE") {
        connected = false;
        await replyJson(route, baseUrl, { deleted: true });
        return;
      }
      await replyJson(route, baseUrl, { id: "acc-gdrive-1", status: "connected" });
    });

    await page.goto("/connectors");
    await expect(page.getByText("Google Drive").first()).toBeVisible();

    await page.getByRole("button", { name: /^Connect$/i }).first().click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByLabel(/Account label/i).fill("user@example.com");
    await dialog.getByRole("button", { name: /Authorize & Connect/i }).click();

    await expect(page.locator("article").getByText("user@example.com")).toBeVisible();

    await page.getByRole("button", { name: /^Disconnect$/i }).first().click();
    await expect(page.locator("article").getByText("user@example.com")).toHaveCount(0);
    await expect(page.getByRole("button", { name: /^Connect$/i }).first()).toBeVisible();
  });
});
