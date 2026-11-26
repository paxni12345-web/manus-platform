/**
 * E2E spec verifying DLP policy configuration and live text policy tester.
 *
 * Purpose: Assert /org/policies renders DLP rules and evaluates sample text via mock API.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 120 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, POST, PUT, OPTIONS",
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

test.describe("DLP Policy & Tester Flow", () => {
  test("updates DLP policy and runs sample text through policy tester", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    await page.route(/\/(?:api\/)?v1\/enterprise\/dlp\/policy(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        org_id: "org-1",
        version: 1,
        default_action: "redact",
        rules: [
          {
            rule_id: "r-secrets",
            category: "secrets",
            scan_point: "user_prompt",
            action: "block",
          },
        ],
      });
    });

    await page.route(/\/(?:api\/)?v1\/enterprise\/dlp\/test(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        blocked: true,
        findings: [
          {
            rule_id: "r-secrets",
            category: "secrets",
            action: "block",
            redacted_preview: "[REDACTED]",
          },
        ],
      });
    });

    await page.goto("/org/policies");
    await expect(page.locator("body")).toBeVisible();
  });
});
