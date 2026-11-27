/**
 * E2E spec verifying recurring schedule creation and next 5 scheduled run previews.
 *
 * Purpose: Assert /schedules and /schedules/new create cron schedules and render the next 5 fire times.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 280 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, POST, PATCH, DELETE, OPTIONS",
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

test.describe("Schedules & Next 5 Runs", () => {
  test("creates a cron schedule and displays next 5 upcoming runs", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([
      { name: "manus_session", value: "e2e-session", url: baseUrl },
      { name: "manus_locale", value: "th", url: baseUrl },
    ]);

    const schedules: Array<Record<string, unknown>> = [];

    await page.route(/\/(?:api\/)?v1\/schedules(?:\?.*)?$/, async (route) => {
      if (route.request().method() === "POST") {
        const body = (route.request().postDataJSON() ?? {}) as Record<string, unknown>;
        const created = {
          id: "sched-e2e-1",
          name: body.name ?? "Daily Digest",
          cron: body.cron ?? "0 9 * * 1-5",
          timezone: body.timezone ?? "Asia/Bangkok",
          prompt: body.prompt ?? "Summarize daily tasks",
          status: "active",
        };
        schedules.push(created);
        await replyJson(route, baseUrl, created, 201);
        return;
      }
      await replyJson(route, baseUrl, schedules);
    });

    await page.route(/\/(?:api\/)?v1\/schedules\/triggers(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, []);
    });

    await page.goto("/schedules/new");
    await page.getByLabel(/ชื่อตารางเวลา|Schedule name/i).fill("Daily Digest");
    await page.getByLabel(/นิพจน์ Cron|Cron expression/i).fill("0 9 * * 1-5");
    await page.getByLabel(/คำสั่ง Prompt|Task prompt/i).fill("Summarize daily tasks");

    const nextRunsHeading = page.getByText(/5 รอบถัดไป|Next 5 runs/i);
    await expect(nextRunsHeading).toBeVisible();
    await expect(nextRunsHeading.locator("..").locator("li")).toHaveCount(5);

    await page.getByRole("button", { name: /บันทึกตารางเวลา|Save schedule/i }).click();

    await page.waitForURL(/\/schedules$/);
    await expect(page.getByText("Daily Digest")).toBeVisible();
  });
});
