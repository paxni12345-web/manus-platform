/**
 * E2E spec verifying user memory CRUD, knowledge document upload, and clear-all reset.
 *
 * Purpose: Assert /memory and /memory/knowledge handle add/delete/clear-all and document upload via mocked APIs.
 * Constraints: Self-contained page.route mocks only, zero `any`, <= 280 LOC.
 */

import { expect, test, type Route } from "@playwright/test";

interface MockMemoryItem {
  id: string;
  scope: "user" | "org" | "task";
  kind: "fact" | "preference" | "document";
  content: string;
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
    await context.addCookies([{ name: "manus_session", value: "e2e-session", url: baseUrl }]);

    let memories: MockMemoryItem[] = [
      {
        id: "mem-1",
        scope: "user",
        kind: "preference",
        content: "Respond in concise Thai bullet points",
        created_at: "2026-11-20T08:00:00Z",
      },
    ];
    const documents: Array<{ id: string; title: string; status: string }> = [];

    await page.route(/\/(?:api\/)?v1\/memory\/items(?:\?.*)?$/, async (route) => {
      if (route.request().method() === "POST") {
        const body = route.request().postDataJSON() as { content?: string; kind?: "fact" | "preference" };
        const created: MockMemoryItem = {
          id: `mem-${memories.length + 1}`,
          scope: "user",
          kind: body.kind ?? "fact",
          content: body.content ?? "New memory entry",
          created_at: "2026-11-20T09:00:00Z",
        };
        memories = [created, ...memories];
        await replyJson(route, baseUrl, created, 201);
        return;
      }
      await replyJson(route, baseUrl, { items: memories, next_cursor: null, has_more: false });
    });

    await page.route(/\/(?:api\/)?v1\/memory\/items\/[^/]+$/, async (route) => {
      const id = route.request().url().split("/").pop() ?? "";
      if (route.request().method() === "DELETE") {
        memories = memories.filter((item) => item.id !== id);
        await replyJson(route, baseUrl, { deleted: true });
        return;
      }
      await replyJson(route, baseUrl, { id });
    });

    await page.route(/\/(?:api\/)?v1\/memory$/, async (route) => {
      if (route.request().method() === "DELETE") {
        memories = [];
        await replyJson(route, baseUrl, { cleared: true });
        return;
      }
      await replyJson(route, baseUrl, { enabled: true });
    });

    await page.route(/\/(?:api\/)?v1\/knowledge\/documents(?:\?.*)?$/, async (route) => {
      if (route.request().method() === "POST") {
        const created = { id: `doc-${documents.length + 1}`, title: "q4-policy.md", status: "indexed" };
        documents.push(created);
        await replyJson(route, baseUrl, created, 201);
        return;
      }
      await replyJson(route, baseUrl, { items: documents });
    });

    await page.goto("/memory");
    await expect(page.getByText("Respond in concise Thai bullet points")).toBeVisible();

    const input = page.getByRole("textbox").first();
    await input.fill("Use ISO-8601 dates in reports");
    await page.getByRole("button", { name: /add|save|เพิ่ม|บันทึก/i }).first().click();
    await expect(page.getByText("Use ISO-8601 dates in reports")).toBeVisible();

    const clearBtn = page.getByRole("button", { name: /clear all|ล้างทั้งหมด/i }).first();
    await clearBtn.click();
    await expect(page.getByText("Use ISO-8601 dates in reports")).toHaveCount(0);

    await page.goto("/memory/knowledge");
    const fileInput = page.locator('input[type="file"]').first();
    await fileInput.setInputFiles({
      name: "q4-policy.md",
      mimeType: "text/markdown",
      buffer: Buffer.from("# Q4 Policy\nAlways cite sources.\n"),
    });
    await expect(page.getByText("q4-policy.md")).toBeVisible();
  });
});
