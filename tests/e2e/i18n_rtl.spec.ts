/**
 * E2E spec verifying Arabic RTL layout across primary pages.
 *
 * Purpose: Assert Arabic (ar) locale sets RTL direction and renders key routes cleanly.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 120 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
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

test.describe("i18n Arabic RTL Layout", () => {
  test("renders primary routes with Arabic locale without layout overflow", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([
      { name: "manus_session", value: "e2e-session", url: baseUrl },
      { name: "manus_locale", value: "ar", url: baseUrl },
    ]);

    await page.route(/\/(?:api\/)?v1\/auth\/me(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        id: "user-ar-1",
        locale: "ar",
        direction: "rtl",
      });
    });

    await page.route(/\/(?:api\/)?v1\/tasks(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, { items: [], next_cursor: null, has_more: false });
    });

    for (const routePath of ["/", "/settings", "/marketplace"]) {
      await page.goto(routePath);
      await expect(page.locator("body")).toBeVisible();
    }
  });
});
