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
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    const nextFiveRuns = [
      "2026-11-23T09:00:00+07:00",
      "2026-11-24T09:00:00+07:00",
      "2026-11-25T09:00:00+07:00",
      "2026-11-26T09:00:00+07:00",
      "2026-11-27T09:00:00+07:00",
    ];
    const schedules: Array<Record<string, unknown>> = [];

    await page.route(/\/(?:api\/)?v1\/schedules(?:\?.*)?$/, async (route) => {
      if (route.request().method() === "POST") {
        const body = route.request().postDataJSON() as Record<string, unknown>;
        const created = {
          id: "sched-e2e-1",
          name: body.name ?? "Daily Digest",
          kind: "cron",
          cron_expr: body.cron_expr ?? "0 9 * * 1-5",
          timezone: body.timezone ?? "Asia/Bangkok",
          misfire_policy: body.misfire_policy ?? "skip",
          prompt: body.prompt ?? "Summarize daily tasks",
          enabled: true,
          next_runs: nextFiveRuns,
        };
        schedules.push(created);
        await replyJson(route, baseUrl, created, 201);
        return;
      }
      await replyJson(route, baseUrl, { items: schedules });
    });

    await page.route(/\/(?:api\/)?v1\/schedules\/sched-e2e-1(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, schedules[0] ?? { id: "sched-e2e-1", next_runs: nextFiveRuns });
    });

    await page.route(/\/(?:api\/)?v1\/schedules\/sched-e2e-1\/runs(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, { items: [] });
    });

    await page.goto("/schedules/new");
    const inputs = page.getByRole("textbox");
    await inputs.nth(0).fill("Daily Digest");
    await inputs.nth(1).fill("0 9 * * 1-5");

    await page.getByRole("button", { name: /create|save|สร้าง|บันทึก/i }).first().click();

    await page.waitForURL(/\/schedules/);
    await expect(page.getByText("Daily Digest")).toBeVisible();
    for (const runTs of nextFiveRuns) {
      await expect(page.getByText(new RegExp(runTs.slice(0, 10)))).toBeVisible();
    }
  });
});
