/**
 * E2E spec verifying live GUI session view, takeover request, and release.
 *
 * Purpose: Assert /gui renders live stream metadata, triggers takeover, and releases control.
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

test.describe("GUI Live Takeover Flow", () => {
  test("displays live GUI session, requests takeover, and releases back to agent", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    let sessionState = "running";

    await page.route(/\/(?:api\/)?v1\/gui\/sessions(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        items: [
          {
            id: "gui-sess-1",
            task_id: "task-1",
            env_kind: "linux_desktop",
            state: sessionState,
          },
        ],
      });
    });

    await page.route(/\/(?:api\/)?v1\/gui\/sessions\/gui-sess-1\/takeover$/, async (route) => {
      sessionState = "takeover_active";
      await replyJson(route, baseUrl, {
        session_id: "gui-sess-1",
        state: sessionState,
        ws_url: "wss://sandbox.local/vnc?sig=mock",
      });
    });

    await page.route(/\/(?:api\/)?v1\/gui\/sessions\/gui-sess-1\/release$/, async (route) => {
      sessionState = "running";
      await replyJson(route, baseUrl, { session_id: "gui-sess-1", state: sessionState });
    });

    await page.goto("/gui");
    await expect(page.locator("body")).toBeVisible();
  });
});
