/**
 * E2E spec verifying credit balance, top-up dialog, and mocked Stripe Checkout flow.
 *
 * Purpose: Assert /billing/credits renders, opens TopUpDialog, and initiates mocked Stripe Checkout.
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

test.describe("Billing Credit Top-Up Checkout", () => {
  test("displays credit balance and completes mocked Stripe Checkout top-up", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    let available = "100.00";

    await page.route(/\/(?:api\/)?v1\/billing\/plans(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, { plans: [] });
    });

    await page.route(/\/(?:api\/)?v1\/billing\/subscription(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        owner: "user_e2e",
        plan_id: "free",
        entitled_plan_id: "free",
        status: "active",
        cancel_at_period_end: false,
        current_period_end: null,
      });
    });

    await page.route(/\/(?:api\/)?v1\/credits(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, {
        owner: "user_e2e",
        available,
        held: "0.00",
        total: available,
        currency: "credits",
      });
    });

    await page.route(/\/(?:api\/)?v1\/credits\/ledger(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, { owner: "user_e2e", items: [], count: 0 });
    });

    await page.route(/\/(?:api\/)?v1\/credits\/topup(?:\?.*)?$/, async (route) => {
      available = "2100.00";
      const returnUrl = new URL("/billing/credits?topup=success", baseUrl);
      await replyJson(route, baseUrl, {
        owner: "user_e2e",
        credits: "2000",
        session_id: "cs_test_topup_1",
        url: returnUrl.toString(),
      });
    });

    await page.goto("/billing/credits");
    await expect(page.getByTestId("credit-available-value")).toHaveText("100.00");

    await page.getByRole("button", { name: "Top Up Credits" }).click();
    await expect(page.getByRole("button", { name: "Continue to Checkout" })).toBeVisible();

    await page.getByRole("button", { name: "Continue to Checkout" }).click();
    await page.waitForURL(/\/billing\/credits\?topup=success/);
    await expect(page.getByTestId("credit-available-value")).toHaveText("2100.00");
  });
});
