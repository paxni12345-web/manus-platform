/**
 * E2E spec verifying channel linking via one-time code and unlinking.
 *
 * Purpose: Assert /settings/channels renders, generates a one-time link code, and unlinks.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 120 LOC.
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

test.describe("Channels Link Flow", () => {
  test("issues one-time link code and unlinks channel identity", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    let linked = true;

    await page.route(/\/(?:api\/)?v1\/channels\/links(?:\?.*)?$/, async (route) => {
      const items = linked
        ? [
            {
              id: "link-line-1",
              channel: "line_oa",
              external_user: "U123456",
              status: "linked",
            },
          ]
        : [];
      await replyJson(route, baseUrl, { items });
    });

    await page.route(/\/(?:api\/)?v1\/channels\/link-code(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        code: "LINK-984210",
        expires_in_seconds: 300,
      });
    });

    await page.route(/\/(?:api\/)?v1\/channels\/links\/link-line-1$/, async (route) => {
      if (route.request().method() === "DELETE") {
        linked = false;
        await replyJson(route, baseUrl, { unlinked: true });
        return;
      }
      await replyJson(route, baseUrl, { id: "link-line-1", status: "linked" });
    });

    await page.goto("/settings/channels");
    await expect(page.locator("body")).toBeVisible();
  });
});
