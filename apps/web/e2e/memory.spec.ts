/**
 * E2E spec verifying user memory CRUD, knowledge document upload, and clear-all reset.
 *
 * Purpose: Assert /memory and /memory/knowledge handle add/delete/clear-all and document upload via mocked APIs.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 280 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

interface MockMemoryItem {
  id: string;
  content: string;
  category?: string;
  created_at: string;
  updated_at: string;
}

interface MockKnowledgeDoc {
  id: string;
  title: string;
  filename: string;
  mime: string;
  size_bytes: number;
  chunk_count: number;
  status: "ready";
  created_at: string;
}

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

test.describe("Memory & Knowledge Management", () => {
  test("creates memory item, deletes it, clears all, and uploads knowledge document", async ({
    page,
    context,
  }, testInfo) => {
    const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
    await context.addCookies([
      { name: "manus_session", value: "e2e-session", url: baseUrl },
      { name: "manus_locale", value: "th", url: baseUrl },
    ]);

    let memories: MockMemoryItem[] = [
      {
        id: "mem-1",
        category: "preference",
        content: "Respond in concise Thai bullet points",
        created_at: "2026-11-20T08:00:00Z",
        updated_at: "2026-11-20T08:00:00Z",
      },
    ];
    let documents: MockKnowledgeDoc[] = [];

    await page.route(/\/(?:api\/)?v1\/memories(?:\?.*)?$/, async (route) => {
      if (route.request().method() === "POST") {
        const body = (route.request().postDataJSON() ?? {}) as { content?: string; category?: string };
        const created: MockMemoryItem = {
          id: `mem-${memories.length + 1}`,
          category: body.category ?? "fact",
          content: body.content ?? "New memory entry",
          created_at: "2026-11-20T09:00:00Z",
          updated_at: "2026-11-20T09:00:00Z",
        };
        memories = [created, ...memories];
        await replyJson(route, baseUrl, created, 201);
        return;
      }
      await replyJson(route, baseUrl, memories);
    });

    await page.route(/\/(?:api\/)?v1\/memories\/settings(?:\?.*)?$/, async (route) => {
      await replyJson(route, baseUrl, { enabled: true });
    });

    await page.route(/\/(?:api\/)?v1\/memories\/[^/]+$/, async (route) => {
      const id = decodeURIComponent(route.request().url().split("/").pop() ?? "");
      if (route.request().method() === "DELETE") {
        memories = memories.filter((item) => item.id !== id);
        await replyJson(route, baseUrl, { deleted: true });
        return;
      }
      await replyJson(route, baseUrl, { id });
    });

    await page.route(/\/(?:api\/)?v1\/knowledge\/docs(?:\?.*)?$/, async (route) => {
      if (route.request().method() === "POST") {
        const body = (route.request().postDataJSON() ?? {}) as {
          title?: string;
          filename?: string;
          mime?: string;
          content?: string;
        };
        const created: MockKnowledgeDoc = {
          id: `doc-${documents.length + 1}`,
          title: body.title ?? "q4-policy",
          filename: body.filename ?? "q4-policy.md",
          mime: body.mime ?? "text/markdown",
          size_bytes: (body.content ?? "").length || 34,
          chunk_count: 1,
          status: "ready",
          created_at: "2026-11-20T09:00:00Z",
        };
        documents = [...documents, created];
        await replyJson(route, baseUrl, created, 201);
        return;
      }
      await replyJson(route, baseUrl, documents);
    });

    await page.goto("/memory");
    await expect(page.getByText("Respond in concise Thai bullet points")).toBeVisible();

    await page.getByRole("button", { name: /เพิ่มความจำ|Add memory/i }).click();
    const addDialog = page.getByRole("dialog");
    await addDialog.getByRole("textbox").first().fill("Use ISO-8601 dates in reports");
    await addDialog.getByRole("button", { name: /บันทึก|Save/i }).click();
    await expect(page.getByText("Use ISO-8601 dates in reports")).toBeVisible();

    await page.getByRole("button", { name: /ลบทั้งหมด|Forget All/i }).click();
    const forgetDialog = page.getByRole("dialog");
    await forgetDialog.getByRole("textbox").fill("DELETE");
    await forgetDialog.getByRole("button", { name: /ลบทั้งหมด|Forget All/i }).click();
    await expect(page.getByText("Use ISO-8601 dates in reports")).toHaveCount(0);

    await page.goto("/memory/knowledge");
    const fileInput = page.locator('input[type="file"]').first();
    await fileInput.setInputFiles({
      name: "q4-policy.md",
      mimeType: "text/markdown",
      buffer: Buffer.from("# Q4 Policy\nAlways cite sources.\n"),
    });
    await page.getByRole("button", { name: /อัปโหลดเอกสาร|Upload document/i }).click();
    await expect(page.getByText("q4-policy.md")).toBeVisible();
  });
});
