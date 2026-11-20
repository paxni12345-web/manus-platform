/**
 * E2E spec verifying time-travel Replay loading, slider/button scrubbing, and Back-to-Live recovery.
 *
 * Purpose: Confirm users can enter Replay mode on finished tasks, inspect earlier steps, and return to live view.
 * Constraints: Self-contained page.route mocks only, zero `any`, < 250 LOC.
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

test.use({ locale: "th-TH" });

test.describe("Timeline Replay Flow", () => {
  test("loads replay events, scrubs timeline slider backward/forward, and returns to live state", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    const taskId = "task-e2e-replay-1";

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
          title: "ตรวจสอบไฟล์ประวัติการรัน",
          prompt: "ตรวจสอบไฟล์ประวัติการรัน",
          mode: "fast",
          status: "done",
          budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
          spent_usd: "0.05",
          sandbox_id: null,
          created_at: "2026-11-15T07:00:00Z",
          finished_at: "2026-11-15T07:01:00Z",
          messages: [],
          deliverables: [],
          plan: { items: [{ id: "p-1", text: "สรุปผลลัพธ์", status: "done" }] },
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
            title: "ตรวจสอบไฟล์ประวัติการรัน",
            mode: "fast",
            status: "done",
            spent_usd: "0.05",
            created_at: "2026-11-15T07:00:00Z",
            finished_at: "2026-11-15T07:01:00Z",
          },
          events: [
            {
              id: "rep-1",
              task_id: taskId,
              seq: 1,
              type: "task_started",
              ts: "2026-11-15T07:00:01Z",
              payload: { mode: "fast" },
            },
            {
              id: "rep-2",
              task_id: taskId,
              seq: 2,
              type: "thought",
              ts: "2026-11-15T07:00:02Z",
              payload: { delta: null, full: "ขั้นที่ 1: กำลังวิเคราะห์โครงสร้างข้อมูล" },
            },
            {
              id: "rep-3",
              task_id: taskId,
              seq: 3,
              type: "terminal_output",
              ts: "2026-11-15T07:00:03Z",
              payload: { session_id: "sh-r1", stream: "stdout", chunk: "Step 3 terminal log output\n" },
            },
            {
              id: "rep-4",
              task_id: taskId,
              seq: 4,
              type: "task_done",
              ts: "2026-11-15T07:00:04Z",
              payload: {
                summary: "สรุปผลขั้นตอนสุดท้ายเรียบร้อยแล้ว",
                deliverables: [],
                assumptions: [],
              },
            },
          ],
          files: [],
        }),
      });
    });

    await page.goto(`/tasks/${taskId}`);

    const replayButton = page.getByRole("button", { name: "ดูย้อนหลัง" });
    await expect(replayButton).toBeVisible();
    await replayButton.click();

    await expect(page.locator("text=เหตุการณ์ที่ 4 / 4")).toBeVisible();
    await expect(page.locator("text=สรุปผลขั้นตอนสุดท้ายเรียบร้อยแล้ว").filter({ visible: true }).first()).toBeVisible();
    await expect(page.getByRole("textbox").filter({ visible: true }).first()).toBeDisabled();

    const slider = page.getByRole("slider", { name: "โหมดย้อนดู (Replay)" });
    await slider.fill("1");
    await expect(page.locator("text=เหตุการณ์ที่ 2 / 4")).toBeVisible();
    await expect(page.locator("text=ขั้นที่ 1: กำลังวิเคราะห์โครงสร้างข้อมูล").filter({ visible: true }).first()).toBeVisible();
    await expect(page.locator("text=สรุปผลขั้นตอนสุดท้ายเรียบร้อยแล้ว").filter({ visible: true })).toHaveCount(0);

    await page.getByRole("button", { name: "Next event" }).click();
    await expect(page.locator("text=เหตุการณ์ที่ 3 / 4")).toBeVisible();

    const isCompact = (page.viewportSize()?.width ?? 1280) < 1024;
    if (isCompact) {
      await page.getByRole("tab", { name: "คอมพิวเตอร์" }).click();
    }
    await expect(page.locator("text=Step 3 terminal log output").filter({ visible: true }).first()).toBeVisible();

    if (isCompact) {
      await page.getByRole("tab", { name: "แชท" }).click();
    }

    await page.getByRole("button", { name: "กลับสู่สด" }).click();
    await expect(page.getByRole("button", { name: "ดูย้อนหลัง" })).toBeVisible();
    await expect(page.locator("text=สด (Live)")).toBeVisible();
    await expect(page.getByRole("textbox").filter({ visible: true }).first()).toBeEnabled();
  });
});
