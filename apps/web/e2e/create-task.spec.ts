/**
 * E2E spec verifying prompt submission -> live plan & terminal stream -> deliverable download.
 *
 * Purpose: Assert end-to-end task creation on Home routes to /tasks/[id], streams SSE, and opens signed download.
 * Constraints: Self-contained page.route mocks only, zero `any`, < 250 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

function sseFrame(taskId: string, seq: number, type: string, payload: Record<string, unknown>): string {
  const event = { id: `ev-${seq}`, task_id: taskId, seq, type, ts: `2026-11-15T08:00:0${seq}Z`, payload };
  return `id: ${seq}\nevent: ${type}\ndata: ${JSON.stringify(event)}\n\n`;
}

function buildCorsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Cache-Control, Last-Event-ID",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  };
}

async function handlePreflight(route: Route, origin: string): Promise<boolean> {
  if (route.request().method() !== "OPTIONS") return false;
  await route.fulfill({ status: 204, headers: buildCorsHeaders(route, origin) });
  return true;
}

async function replyJson(route: Route, origin: string, body: unknown, status = 200): Promise<void> {
  if (await handlePreflight(route, origin)) return;
  await route.fulfill({ status, headers: buildCorsHeaders(route, origin), contentType: "application/json", body: JSON.stringify(body) });
}

test.use({ locale: "th-TH" });

test.describe("Create Task & Deliverable Download", () => {
  test("submits prompt on Home, streams live plan and terminal output, and downloads deliverable", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    const taskId = "task-e2e-create-1";
    const now = "2026-11-15T08:00:00Z";
    const deliverableFile = {
      id: "file-report-1",
      task_id: taskId,
      path: "output/sales-summary.md",
      mime: "text/markdown",
      size: 1248,
      storage_key: "tasks/task-e2e-create-1/sales-summary.md",
      is_deliverable: true,
      created_at: "2026-11-15T08:00:05Z",
    };

    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    let createdPrompt = "";
    let signedUrlRequested = false;

    await page.route(/\/(?:api\/)?v1\/tasks(?:\?.*)?$/, async (route) => {
      if (route.request().method() === "POST") {
        const body = route.request().postDataJSON() as { prompt?: string; mode?: string };
        createdPrompt = body.prompt ?? "";
        await replyJson(route, baseUrl, {
          id: taskId,
          user_id: "user-1",
          title: "วิเคราะห์ยอดขาย Q4",
          prompt: createdPrompt,
          mode: body.mode ?? "fast",
          status: "queued",
          budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
          spent_usd: "0.00",
          sandbox_id: null,
          created_at: now,
          finished_at: null,
        }, 201);
        return;
      }
      await replyJson(route, baseUrl, { items: [], next_cursor: null, has_more: false });
    });

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}$`), async (route) => {
      await replyJson(route, baseUrl, {
        id: taskId,
        user_id: "user-1",
        title: "วิเคราะห์ยอดขาย Q4",
        prompt: createdPrompt || "วิเคราะห์ยอดขาย Q4",
        mode: "fast",
        status: "running",
        budget: { max_usd: "1.00", max_steps: 80, max_seconds: 1800 },
        spent_usd: "0.08",
        sandbox_id: "sbx-1",
        created_at: now,
        finished_at: null,
        messages: [],
        deliverables: [],
        plan: { items: [] },
      });
    });

    const sseBody = [
      sseFrame(taskId, 1, "task_started", { mode: "fast" }),
      sseFrame(taskId, 2, "plan_updated", {
        plan: {
          items: [
            { id: "p-1", text: "วิเคราะห์ไฟล์และคำนวณยอดขาย", status: "done" },
            { id: "p-2", text: "สร้างรายงานสรุปผล Markdown", status: "in_progress" },
          ],
        },
      }),
      sseFrame(taskId, 3, "tool_call", {
        step_id: "step-1",
        tool: "shell_exec",
        args_preview: { command: "python summarize.py" },
      }),
      sseFrame(taskId, 4, "terminal_output", {
        session_id: "term-1",
        stream: "stdout",
        chunk: "$ python summarize.py\nProcessed 42 Q4 records\n",
      }),
      sseFrame(taskId, 5, "tool_result", {
        step_id: "step-1",
        ok: true,
        output_preview: "Processed 42 Q4 records",
        artifacts: [deliverableFile],
        error: null,
      }),
      sseFrame(taskId, 6, "task_done", {
        summary: "จัดทำรายงานสรุปยอดขาย Q4 เรียบร้อยแล้ว",
        deliverables: [deliverableFile],
        assumptions: [],
      }),
    ].join("");

    await page.route(new RegExp(`/(?:api/)?v1/tasks/${taskId}/events$`), async (route) => {
      if (await handlePreflight(route, baseUrl)) return;
      await route.fulfill({
        status: 200,
        headers: buildCorsHeaders(route, baseUrl),
        contentType: "text/event-stream",
        body: sseBody,
      });
    });

    await page.route(/\/(?:api\/)?v1\/files\/file-report-1$/, async (route) => {
      if (route.request().method() !== "OPTIONS") signedUrlRequested = true;
      await replyJson(route, baseUrl, {
        url: `${baseUrl}/mock-download/sales-summary.md`,
        expires_at: "2026-11-15T09:00:00Z",
      });
    });

    await page.route("**/mock-download/sales-summary.md", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "text/markdown",
        body: "# Q4 Sales Summary\n\nTotal rows: 42\n",
      });
    });

    await page.goto("/");
    const promptInput = page.getByLabel("เริ่มงาน");
    await promptInput.fill("วิเคราะห์ยอดขาย Q4 และสร้างไฟล์ output/sales-summary.md");
    await page.getByRole("button", { name: "เริ่มงาน" }).click();

    await expect(page).toHaveURL(new RegExp(`/tasks/${taskId}$`));
    expect(createdPrompt).toBe("วิเคราะห์ยอดขาย Q4 และสร้างไฟล์ output/sales-summary.md");

    await expect(page.locator("text=วิเคราะห์ไฟล์และคำนวณยอดขาย").filter({ visible: true }).first()).toBeVisible();
    await expect(page.locator("text=จัดทำรายงานสรุปยอดขาย Q4 เรียบร้อยแล้ว").filter({ visible: true }).first()).toBeVisible();

    const viewportWidth = page.viewportSize()?.width ?? 1280;
    if (viewportWidth < 1024) {
      await page.getByRole("tab", { name: "คอมพิวเตอร์" }).click();
    }
    await expect(page.locator("text=Processed 42 Q4 records").filter({ visible: true }).first()).toBeVisible();

    if (viewportWidth < 1024) {
      await page.getByRole("tab", { name: "แชท" }).click();
    }

    const downloadButton = page
      .getByRole("button", { name: "ดาวน์โหลดไฟล์: sales-summary.md" })
      .filter({ visible: true })
      .first();
    await expect(downloadButton).toBeVisible();

    const popupPromise = page.waitForEvent("popup");
    await downloadButton.click();
    const popup = await popupPromise;
    expect(popup.url()).toContain("/mock-download/sales-summary.md");
    expect(signedUrlRequested).toBe(true);
    await popup.close();
  });
});
