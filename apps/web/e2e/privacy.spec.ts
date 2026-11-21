/**
 * E2E spec verifying PDPA/GDPR data export and account deletion request flows.
 *
 * Purpose: Assert /settings/privacy submits export and deletion requests and lists request status.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 280 LOC.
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

test.describe("PDPA Privacy Export & Deletion", () => {
  test("submits data export and data deletion requests and shows status", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    const requests: Array<{ id: string; kind: string; status: string; created_at: string }> = [];

    await page.route(/\/(?:api\/)?v1\/privacy\/requests(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, { items: requests });
    });

    await page.route(/\/(?:api\/)?v1\/privacy\/export$/, async (route) => {
      const created = {
        id: "priv-exp-1",
        kind: "export",
        status: "queued",
        created_at: "2026-11-20T08:00:00Z",
      };
      requests.unshift(created);
      await replyJson(route, baseUrl, created, 202);
    });

    await page.route(/\/(?:api\/)?v1\/privacy\/delete$/, async (route) => {
      const created = {
        id: "priv-del-1",
        kind: "delete",
        status: "pending_verification",
        created_at: "2026-11-20T08:05:00Z",
      };
      requests.unshift(created);
      await replyJson(route, baseUrl, created, 202);
    });

    await page.goto("/settings/privacy");

    const exportBtn = page.getByRole("button", { name: /export|ส่งออกข้อมูล/i }).first();
    await expect(exportBtn).toBeVisible();
    await exportBtn.click();
    await expect(page.getByText(/priv-exp-1|queued|export/i).first()).toBeVisible();

    const deleteBtn = page.getByRole("button", { name: /delete|ลบข้อมูล/i }).first();
    await expect(deleteBtn).toBeVisible();
    await deleteBtn.click();
    await expect(page.getByText(/priv-del-1|pending|delete/i).first()).toBeVisible();
  });
});
