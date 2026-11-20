/**
 * E2E spec verifying iPhone mobile viewport tabs (Chat / Computer / Plan) and zero horizontal overflow.
 *
 * Purpose: Guarantee mobile workspace usability on 390x844 viewports without unintended horizontal scrolling.
 * Constraints: Self-contained page.route mocks only, zero `any`, < 250 LOC.
 */

import { expect, test, type Page, type Route } from "@playwright/test";

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  };
}

test.use({
  locale: "th-TH",
  viewport: { width: 390, height: 844 },
  hasTouch: true,
  isMobile: true,
});

async function assertNoHorizontalOverflow(page: Page): Promise<void> {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }));
  expect(metrics.innerWidth).toBeLessThanOrEqual(390);
  expect(metrics.scrollWidth).toBeLessThanOrEqual(metrics.innerWidth);
}

test.describe("Mobile iPhone Viewport", () => {
  test("switches Chat, Computer, and Plan tabs cleanly with zero horizontal scroll", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    const taskId = "task-e2e-mobile-1";

    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    await page.route(/\/(?:api\/)?v1\/tasks(?:\?.*)?$/, async (route) => {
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

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}$`), async (route) => {
      const headers = corsHeaders(route, baseUrl);
      if (route.request().method() === "OPTIONS") {
        await route.fulfill({ status: 204, headers });
        return;
      }
      await route.fulfill({
        status: 200,
        headers,
        contentType: "application/json",
        body: JSON.stringify({
          id: taskId,
          user_id: "user-1",
          title: "ทดสอบมุมมองมือถือ",
          prompt: "ทดสอบมุมมองมือถือ",
          mode: "fast",
          status: "done",
          budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
          spent_usd: "0.03",
          sandbox_id: null,
          created_at: "2026-11-15T08:20:00Z",
          finished_at: "2026-11-15T08:20:10Z",
          messages: [],
          deliverables: [],
          plan: { items: [{ id: "mp-1", text: "ตรวจสอบหน้าจอบนมือถือ", status: "done" }] },
        }),
      });
    });

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}/replay$`), async (route) => {
      const headers = corsHeaders(route, baseUrl);
      if (route.request().method() === "OPTIONS") {
        await route.fulfill({ status: 204, headers });
        return;
      }
      await route.fulfill({
        status: 200,
        headers,
        contentType: "application/json",
        body: JSON.stringify({
          task: {
            id: taskId,
            title: "ทดสอบมุมมองมือถือ",
            mode: "fast",
            status: "done",
            spent_usd: "0.03",
            created_at: "2026-11-15T08:20:00Z",
            finished_at: "2026-11-15T08:20:10Z",
          },
          events: [
            {
              id: "me-1",
              task_id: taskId,
              seq: 1,
              type: "thought",
              ts: "2026-11-15T08:20:02Z",
              payload: { delta: null, full: "ข้อความตอบกลับบนมือถือพร้อมใช้งาน" },
            },
            {
              id: "me-2",
              task_id: taskId,
              seq: 2,
              type: "terminal_output",
              ts: "2026-11-15T08:20:04Z",
              payload: { session_id: "m-sh", stream: "stdout", chunk: "mobile-terminal-check-ok\n" },
            },
          ],
          files: [],
        }),
      });
    });

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "สั่งให้เอเจนต์ทำงานแทนคุณ" })).toBeVisible();
    await assertNoHorizontalOverflow(page);

    await page.goto(`/tasks/${taskId}`);
    const mobileNav = page.getByRole("navigation", { name: "สลับมุมมองมือถือ" });
    await expect(mobileNav).toBeVisible();

    const chatTab = mobileNav.getByRole("tab", { name: "แชท" });
    const computerTab = mobileNav.getByRole("tab", { name: "คอมพิวเตอร์" });
    const planTab = mobileNav.getByRole("tab", { name: "แผนงาน" });

    await expect(chatTab).toHaveAttribute("aria-selected", "true");
    await expect(page.locator("text=ตรวจสอบหน้าจอบนมือถือ").filter({ visible: true }).first()).toBeVisible();
    await assertNoHorizontalOverflow(page);

    await page.getByRole("button", { name: "ดูย้อนหลัง" }).click();
    await expect(page.locator("text=ข้อความตอบกลับบนมือถือพร้อมใช้งาน").filter({ visible: true }).first()).toBeVisible();
    await assertNoHorizontalOverflow(page);

    await computerTab.click();
    await expect(computerTab).toHaveAttribute("aria-selected", "true");
    await expect(page.locator("text=mobile-terminal-check-ok").filter({ visible: true }).first()).toBeVisible();
    await assertNoHorizontalOverflow(page);

    await planTab.click();
    await expect(planTab).toHaveAttribute("aria-selected", "true");
    await expect(page.locator("text=Cost Guard").filter({ visible: true }).first()).toBeVisible();
    await assertNoHorizontalOverflow(page);
  });
});
