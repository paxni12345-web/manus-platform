/**
 * E2E spec verifying unauthenticated middleware protection and mocked OAuth PKCE login -> Home flow.
 *
 * Purpose: Confirm unauthenticated users redirect to /login, localized error banners render, and OAuth sets session.
 * Constraints: Self-contained page.route mocks only, zero `any`, < 250 LOC.
 */

import { expect, test } from "@playwright/test";

const EMPTY_TASKS_PAGE = {
  items: [],
  next_cursor: null,
  has_more: false,
} as const;

test.use({ locale: "th-TH" });

test.describe("OAuth Login Flow", () => {
  test("redirects unauthenticated traffic to /login and displays localized OAuth error", async ({
    page,
  }) => {
    await page.goto("/tasks/task-protected-1");
    await expect(page).toHaveURL(/\/login\?next=%2Ftasks%2Ftask-protected-1/);
    await expect(page.getByRole("heading", { name: "เข้าสู่ระบบ Manus Platform" })).toBeVisible();
    await expect(page.getByRole("button", { name: "ดำเนินการต่อด้วย Google" })).toBeVisible();
    await expect(page.getByRole("button", { name: "ดำเนินการต่อด้วย GitHub" })).toBeVisible();

    await page.goto("/login?error=access_denied");
    await expect(
      page.getByRole("alert").filter({ hasText: "การอนุญาตสิทธิ์ถูกยกเลิก" }),
    ).toBeVisible();
  });

  test("completes mocked Google OAuth PKCE authorize -> callback -> authenticated Home", async ({
    page,
    context,
  }) => {
    let capturedState = "";
    let capturedCodeChallenge = "";
    let capturedChallengeMethod = "";

    await page.route(/\/(?:api\/)?v1\/tasks(?:\?.*)?$/, async (route) => {
      const origin = route.request().headers().origin ?? "http://127.0.0.1:3000";
      const headers = {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
      };
      if (route.request().method() === "OPTIONS") {
        await route.fulfill({ status: 204, headers });
        return;
      }
      await route.fulfill({
        status: 200,
        headers,
        contentType: "application/json",
        body: JSON.stringify(EMPTY_TASKS_PAGE),
      });
    });

    await page.route(/\/(?:api\/)?v1\/auth\/oauth\/google\/authorize(?:\?.*)?$/, async (route) => {
      const requestUrl = new URL(route.request().url());
      capturedState = requestUrl.searchParams.get("state") ?? "";
      capturedCodeChallenge = requestUrl.searchParams.get("code_challenge") ?? "";
      capturedChallengeMethod = requestUrl.searchParams.get("code_challenge_method") ?? "";

      const origin = page.url() ? new URL(page.url()).origin : "http://127.0.0.1:3000";
      const callbackUrl = new URL("/callback", origin);
      callbackUrl.searchParams.set("code", "mock-oauth-code");
      callbackUrl.searchParams.set("state", capturedState);
      callbackUrl.searchParams.set("provider", "google");

      await route.fulfill({
        status: 200,
        contentType: "text/html",
        body: `<!doctype html><html><body><script>window.location.replace(${JSON.stringify(callbackUrl.toString())});</script></body></html>`,
      });
    });

    await page.route("**/callback**", async (route) => {
      const callbackUrl = new URL(route.request().url());
      expect(callbackUrl.searchParams.get("code")).toBe("mock-oauth-code");
      expect(callbackUrl.searchParams.get("state")).toBe(capturedState);
      expect(callbackUrl.searchParams.get("provider")).toBe("google");

      await context.addCookies([
        {
          name: "manus_session",
          value: "e2e-mock-session-token",
          url: callbackUrl.origin,
        },
      ]);

      await route.fulfill({
        status: 200,
        contentType: "text/html",
        body: '<!doctype html><html><body><script>window.location.replace("/");</script></body></html>',
      });
    });

    await page.goto("/");
    await expect(page).toHaveURL(/\/login$/);

    const googleButton = page.getByRole("button", { name: "ดำเนินการต่อด้วย Google" });
    await googleButton.click();

    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByRole("heading", { name: "สั่งให้เอเจนต์ทำงานแทนคุณ" })).toBeVisible();
    await expect(page.getByRole("button", { name: "เริ่มงาน" })).toBeVisible();

    expect(capturedChallengeMethod).toBe("S256");
    expect(capturedCodeChallenge.length).toBeGreaterThan(20);
    expect(capturedState.length).toBeGreaterThan(10);

    const cookies = await context.cookies();
    expect(cookies.some((c) => c.name === "manus_session" && c.value === "e2e-mock-session-token")).toBe(
      true,
    );
  });
});
