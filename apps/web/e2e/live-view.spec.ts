/**
 * E2E spec verifying live Computer tab auto-switching, user interjection, ask_user reply, and approval gating.
 *
 * Purpose: Drive multi-stage SSE polling with deterministic handshakes and verify interactive message POSTs.
 * Constraints: Self-contained page.route mocks only, zero `any`, < 250 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

const TINY_PNG_DATA_URI =
  "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";

interface Deferred {
  readonly promise: Promise<void>;
  readonly resolve: () => void;
}

function createDeferred(): Deferred {
  let resolveFn = (): void => undefined;
  const promise = new Promise<void>((res) => { resolveFn = res; });
  return { promise, resolve: resolveFn };
}

function sseFrame(event: Record<string, unknown>, retryMs?: number): string {
  const retryLine = retryMs !== undefined ? `retry: ${retryMs}\n` : "";
  return `${retryLine}id: ${String(event.seq)}\nevent: ${String(event.type)}\ndata: ${JSON.stringify(event)}\n\n`;
}

function corsHeaders(route: Route, originFallback: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? originFallback,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Cache-Control, Last-Event-ID",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  };
}

test.use({ locale: "th-TH" });

test.describe("Live Workspace Interactions", () => {
  test("auto-switches Computer tabs, answers ask_user, approves high-risk action, and sends interjection", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    const taskId = "task-e2e-live-1";

    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    const browserGate = createDeferred();
    let askGate = createDeferred();
    let approvalGate = createDeferred();
    let interjectGate = createDeferred();
    let pollStage = 0;

    const postedMessages: Array<{ content?: string | null; approval_id?: string | null; approved?: boolean | null }> = [];

    await page.route(/\/(?:api\/)?v1\/tasks(?:\?.*)?$/, async (route) => {
      const headers = corsHeaders(route, baseUrl);
      if (route.request().method() === "OPTIONS") { await route.fulfill({ status: 204, headers }); return; }
      await route.fulfill({ status: 200, headers, contentType: "application/json", body: JSON.stringify({ items: [], next_cursor: null, has_more: false }) });
    });

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}$`), async (route) => {
      const headers = corsHeaders(route, baseUrl);
      if (route.request().method() === "OPTIONS") { await route.fulfill({ status: 204, headers }); return; }
      await route.fulfill({
        status: 200,
        headers,
        contentType: "application/json",
        body: JSON.stringify({
          id: taskId,
          user_id: "user-1",
          title: "ตรวจสอบเว็บและปรับแต่งระบบ",
          prompt: "ตรวจสอบเว็บและปรับแต่งระบบ",
          mode: "deep",
          status: "running",
          budget: { max_usd: "2.00", max_steps: 80, max_seconds: 1800 },
          spent_usd: "0.12",
          sandbox_id: "sbx-live-1",
          created_at: "2026-11-15T08:10:00Z",
          finished_at: null,
          messages: [],
          deliverables: [],
          plan: { items: [] },
        }),
      });
    });

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}/messages$`), async (route) => {
      const headers = corsHeaders(route, baseUrl);
      if (route.request().method() === "OPTIONS") { await route.fulfill({ status: 204, headers }); return; }
      const payload = route.request().postDataJSON() as { content?: string | null; approval_id?: string | null; approved?: boolean | null };
      postedMessages.push(payload);
      await route.fulfill({ status: 200, headers, contentType: "application/json", body: JSON.stringify({ ok: true }) });
      if (payload.content === "ภาษาไทย") askGate.resolve();
      else if (payload.content === "แนบตารางเปรียบเทียบด้วยนะ") interjectGate.resolve();
    });

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}/events$`), async (route) => {
      const headers = corsHeaders(route, baseUrl);
      if (route.request().method() === "OPTIONS") { await route.fulfill({ status: 204, headers }); return; }
      if (pollStage === 0) {
        pollStage = 1;
        const body = [
          sseFrame({ id: "l-1", task_id: taskId, seq: 1, type: "task_started", ts: "2026-11-15T08:10:01Z", payload: { mode: "deep" } }, 40),
          sseFrame({ id: "l-2", task_id: taskId, seq: 2, type: "tool_call", ts: "2026-11-15T08:10:02Z", payload: { step_id: "s-term", tool: "shell_exec", args_preview: { cmd: "uname -a" } } }),
          sseFrame({ id: "l-3", task_id: taskId, seq: 3, type: "terminal_output", ts: "2026-11-15T08:10:03Z", payload: { session_id: "sh-1", stream: "stdout", chunk: "Linux sandbox-node\n" } }),
          sseFrame({ id: "l-4", task_id: taskId, seq: 4, type: "tool_result", ts: "2026-11-15T08:10:04Z", payload: { step_id: "s-term", ok: true, output_preview: "Linux sandbox-node", artifacts: [], error: null } }),
        ].join("");
        await route.fulfill({ status: 200, headers, contentType: "text/event-stream", body });
        return;
      }

      if (pollStage === 1) {
        await browserGate.promise;
        pollStage = 2;
        const body = [
          sseFrame({ id: "l-5", task_id: taskId, seq: 5, type: "tool_call", ts: "2026-11-15T08:10:05Z", payload: { step_id: "s-br", tool: "browser_navigate", args_preview: { url: "https://example.org/pricing" } } }, 40),
          sseFrame({ id: "l-6", task_id: taskId, seq: 6, type: "browser_frame", ts: "2026-11-15T08:10:06Z", payload: { image_ref: TINY_PNG_DATA_URI, url: "https://example.org/pricing", title: "Pricing Page" } }),
          sseFrame({ id: "l-7", task_id: taskId, seq: 7, type: "tool_result", ts: "2026-11-15T08:10:07Z", payload: { step_id: "s-br", ok: true, output_preview: "Navigated", artifacts: [], error: null } }),
          sseFrame({ id: "l-8", task_id: taskId, seq: 8, type: "ask_user", ts: "2026-11-15T08:10:08Z", payload: { question: "ต้องการสรุปเป็นภาษาไทยหรืออังกฤษ?", options: ["ภาษาไทย", "English"], allow_free_text: true } }),
        ].join("");
        await route.fulfill({ status: 200, headers, contentType: "text/event-stream", body });
        return;
      }

      if (pollStage === 2) {
        await askGate.promise;
        pollStage = 3;
        const expiresAt = new Date(Date.now() + 300_000).toISOString();
        const body = [
          sseFrame({ id: "l-9", task_id: taskId, seq: 9, type: "user_message", ts: "2026-11-15T08:10:09Z", payload: { message_id: "m-ask-1", content: "ภาษาไทย", attachments: [] } }, 40),
          sseFrame({ id: "l-10", task_id: taskId, seq: 10, type: "approval_requested", ts: "2026-11-15T08:10:10Z", payload: { approval_id: "apr-deploy-1", action: "POST https://api.example.com/publish", risk: "high", expires_at: expiresAt } }),
        ].join("");
        await route.fulfill({ status: 200, headers, contentType: "text/event-stream", body });
        return;
      }

      if (pollStage === 3) {
        await approvalGate.promise;
        pollStage = 4;
        const body = sseFrame({ id: "l-11", task_id: taskId, seq: 11, type: "approval_resolved", ts: "2026-11-15T08:10:11Z", payload: { approval_id: "apr-deploy-1", approved: true, resolved_by: "user-1" } }, 40);
        await route.fulfill({ status: 200, headers, contentType: "text/event-stream", body });
        return;
      }

      if (pollStage === 4) {
        await interjectGate.promise;
        pollStage = 5;
        const body = [
          sseFrame({ id: "l-12", task_id: taskId, seq: 12, type: "user_message", ts: "2026-11-15T08:10:12Z", payload: { message_id: "m-int-1", content: "แนบตารางเปรียบเทียบด้วยนะ", attachments: [] } }),
          sseFrame({ id: "l-13", task_id: taskId, seq: 13, type: "task_done", ts: "2026-11-15T08:10:13Z", payload: { summary: "เผยแพร่และแนบตารางเปรียบเทียบเสร็จสิ้นแล้ว", deliverables: [], assumptions: [] } }),
        ].join("");
        await route.fulfill({ status: 200, headers, contentType: "text/event-stream", body });
        return;
      }

      await route.fulfill({ status: 200, headers, contentType: "text/event-stream", body: ": keepalive\n\n" });
    });

    await page.goto(`/tasks/${taskId}`);
    const isCompact = (page.viewportSize()?.width ?? 1280) < 1024;
    if (isCompact) {
      await page.getByRole("tab", { name: "คอมพิวเตอร์" }).click();
    }

    const terminalTab = page.getByRole("tab", { name: "เทอร์มินัล" }).filter({ visible: true }).first();
    await expect(terminalTab).toHaveAttribute("aria-selected", "true");
    await expect(page.locator("text=Linux sandbox-node").filter({ visible: true }).first()).toBeVisible();

    browserGate.resolve();

    const browserTab = page.getByRole("tab", { name: "เบราว์เซอร์" }).filter({ visible: true }).first();
    await expect(browserTab).toHaveAttribute("aria-selected", "true");
    await expect(page.locator('input[value="https://example.org/pricing"]').filter({ visible: true }).first()).toBeVisible();

    if (isCompact) {
      await page.getByRole("tab", { name: "แชท" }).click();
    }

    await expect(page.locator("text=ต้องการสรุปเป็นภาษาไทยหรืออังกฤษ?").filter({ visible: true }).first()).toBeVisible();
    await page.getByRole("button", { name: "ภาษาไทย" }).filter({ visible: true }).first().click();

    await expect(page.locator("text=POST https://api.example.com/publish").filter({ visible: true }).first()).toBeVisible();
    await expect(page.locator("text=สูง").filter({ visible: true }).first()).toBeVisible();
    await page.getByRole("button", { name: "อนุมัติ" }).filter({ visible: true }).first().click();

    await expect(page.locator("text=อนุมัติแล้ว").filter({ visible: true }).first()).toBeVisible();
    approvalGate.resolve();
    await expect(page.locator("text=POST https://api.example.com/publish").filter({ visible: true })).toHaveCount(0);

    const interjectBox = page.getByRole("textbox").filter({ visible: true }).first();
    await interjectBox.fill("แนบตารางเปรียบเทียบด้วยนะ");
    await page.getByRole("button", { name: "ส่ง" }).filter({ visible: true }).first().click();

    await expect(page.locator("text=แนบตารางเปรียบเทียบด้วยนะ").filter({ visible: true }).first()).toBeVisible();
    await expect(page.locator("text=เผยแพร่และแนบตารางเปรียบเทียบเสร็จสิ้นแล้ว").filter({ visible: true }).first()).toBeVisible();

    expect(postedMessages).toEqual([
      { content: "ภาษาไทย" },
      { approval_id: "apr-deploy-1", approved: true },
      { content: "แนบตารางเปรียบเทียบด้วยนะ", attachments: [] },
    ]);

    askGate = createDeferred();
    approvalGate = createDeferred();
    interjectGate = createDeferred();
    await page.unrouteAll({ behavior: "ignoreErrors" });
  });
});
