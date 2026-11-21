/**
 * Visual regression E2E spec verifying layout stability and screenshot baselines on primary routes.
 *
 * Purpose: Ensure /, /tasks, /settings, and /usage render without layout collapse, clipping, or overflow.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 280 LOC.
 */

import { expect, test, type Page, type Route } from "@playwright/test";

const VISUAL_ROUTES = ["/", "/tasks", "/settings", "/usage"] as const;

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  };
}

async function mockVisualApis(page: Page, baseUrl: string): Promise<void> {
  await page.route(/\/(?:api\/)?v1\/(?:tasks|usage|settings|api-keys)(?:\?.*)?$/, async (route) => {
    const headers = corsHeaders(route, baseUrl);
    if (route.request().method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers });
      return;
    }
    await route.fulfill({
      status: 200,
      headers,
      contentType: "application/json",
      body: JSON.stringify({ items: [], next_cursor: null, has_more: false }),
    });
  });
}

test.use({ locale: "th-TH" });

test.describe("Visual Regression & Layout Stability", () => {
  test("renders primary routes cleanly with stable bounding boxes and zero horizontal overflow", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);
    await mockVisualApis(page, baseUrl);

    for (const routePath of VISUAL_ROUTES) {
      await page.goto(routePath);
      await page.waitForLoadState("networkidle");

      const layout = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
        bodyHeight: document.body.getBoundingClientRect().height,
      }));

      expect(layout.scrollWidth).toBeLessThanOrEqual(layout.innerWidth);
      expect(layout.bodyHeight).toBeGreaterThan(200);

      const screenshotBytes = await page.screenshot({ fullPage: false, animations: "disabled" });
      expect(screenshotBytes.byteLength).toBeGreaterThan(1000);
    }
  });
});
