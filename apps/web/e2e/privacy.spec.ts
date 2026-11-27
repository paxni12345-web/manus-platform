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

    await page.route(/\/(?:api\/)?v1\/privacy\/consents(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, { analytics: false, telemetry: false, marketing: false });
    });

    await page.route(/\/(?:api\/)?v1\/privacy\/export$/, async (route) => {
      const created = {
        id: "priv-exp-1",
        kind: "export",
        status: "queued",
        created_at: "2026-11-20T08:00:00Z",
      };
      await replyJson(route, baseUrl, created, 202);
    });

    await page.route(/\/(?:api\/)?v1\/privacy\/delete$/, async (route) => {
      const created = {
        id: "priv-del-1",
        kind: "delete",
        status: "pending_verification",
        created_at: "2026-11-20T08:05:00Z",
      };
      await replyJson(route, baseUrl, created, 202);
    });

    await page.goto("/settings/privacy");

    const exportBtn = page.getByRole("button", { name: /Request export/i });
    await expect(exportBtn).toBeVisible();
    await exportBtn.click();
    await expect(page.getByText(/Data export requested/i)).toBeVisible();

    await page.getByRole("button", { name: /Delete account/i }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog).toBeVisible();
    await dialog.getByLabel(/Re-authentication password/i).fill("e2e-test-pass");
    await dialog.getByRole("button", { name: /Confirm deletion/i }).click();
    await expect(page.getByText(/Account deletion requested/i)).toBeVisible();
  });
});
