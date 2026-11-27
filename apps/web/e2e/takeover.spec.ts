/**
 * E2E spec verifying browser takeover activate -> input -> release lifecycle.
 *
 * Purpose: Assert /tasks/[id]/takeover activates human control, tracks active state, and releases back to agent.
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

test.describe("Browser Takeover Flow", () => {
  test("activates takeover control and releases back to agent", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    const taskId = "task-takeover-1";
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    let takeoverState: "requested" | "active" | "released" = "requested";

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}$`), async (route) => {
      await replyJson(route, baseUrl, {
        id: taskId,
        user_id: "user-1",
        title: "Login to Portal",
        prompt: "Log in and download invoice",
        mode: "fast",
        status: "waiting_human",
        budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
        spent_usd: "0.12",
        sandbox_id: "sbx-takeover-1",
        created_at: "2026-11-20T08:00:00Z",
        finished_at: null,
        messages: [],
        deliverables: [],
        plan: { items: [] },
      });
    });

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}/takeover$`), async (route) => {
      await replyJson(route, baseUrl, {
        task_id: taskId,
        state: takeoverState,
        reason: "login",
        ws_url: `ws://127.0.0.1:3000/v1/tasks/${taskId}/takeover/ws?token=signed-takeover-tok`,
        expires_at: "2026-11-20T08:15:00Z",
      });
    });

    await page.routeWebSocket(
      new RegExp(`/v1/tasks/${taskId}/takeover/ws`),
      async (ws) => {
        ws.onMessage(() => undefined);
      },
    );

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}/takeover/start$`), async (route) => {
      takeoverState = "active";
      await replyJson(route, baseUrl, {
        session_id: "takeover-1",
        task_id: taskId,
        state: takeoverState,
        ws_url: `ws://127.0.0.1:3000/v1/tasks/${taskId}/takeover/ws?token=signed-takeover-tok`,
        expires_at: "2026-11-20T08:15:00Z",
      });
    });

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}/takeover/release$`), async (route) => {
      takeoverState = "released";
      await replyJson(route, baseUrl, {
        task_id: taskId,
        state: takeoverState,
      });
    });

    await page.goto(`/tasks/${taskId}/takeover`);

    const takeControlBtn = page.getByRole("button", { name: /Take Control/i });
    await expect(takeControlBtn).toBeVisible();
    await takeControlBtn.click();

    const releaseBtn = page.getByRole("button", { name: /Release Control/i });
    await expect(releaseBtn).toBeVisible();
    await releaseBtn.click();

    await expect(page.getByText(/Control released — agent resumed/i)).toBeVisible();
  });
});
