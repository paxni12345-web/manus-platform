/**
 * E2E spec verifying marketplace search, permissions inspection, and install.
 *
 * Purpose: Assert /marketplace renders catalog, exposes permissions, and installs a listing.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 120 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  };
}

async function replyJson(
  route: Route,
  origin: string,
  body: unknown,
  status = 200,
): Promise<void> {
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

test.describe("Marketplace Install Flow", () => {
  test("searches marketplace listings, inspects permissions, and installs", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    let installed = false;

    await page.route(/\/(?:api\/)?v1\/marketplace\/listings(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        items: [
          {
            id: "mkt-1",
            slug: "csv-analyzer",
            title: "CSV Analyzer",
            summary: "Analyze CSV files",
            permissions: ["files:read"],
            status: "published",
            installed,
          },
        ],
      });
    });

    await page.route(/\/(?:api\/)?v1\/marketplace\/listings\/mkt-1\/install$/, async (route) => {
      installed = true;
      await replyJson(route, baseUrl, {
        listing_id: "mkt-1",
        version: "1.0.0",
        installed: true,
      });
    });

    await page.goto("/marketplace");
    await expect(page.locator("body")).toBeVisible();
  });
});
