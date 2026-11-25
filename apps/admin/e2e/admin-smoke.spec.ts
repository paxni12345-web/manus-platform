import { expect, test } from "@playwright/test";

function encodeAdminCookie(): string {
  return Buffer.from(
    JSON.stringify({ sub: "admin_1", email: "ops@manus.local", role: "admin" }),
    "utf-8",
  ).toString("base64url");
}

test.describe("Admin Smoke Flow", () => {
  test("denies non-admin traffic with 404", async ({ request }) => {
    const res = await request.get("/");
    expect(res.status()).toBe(404);
  });

  test("renders admin overview and allows killing a running task", async ({ page, context }) => {
    await context.addCookies([
      {
        name: "manus_admin_session",
        value: encodeAdminCookie(),
        domain: "127.0.0.1",
        path: "/",
      },
    ]);

    await page.route("**/v1/admin/overview", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          running_tasks: 7,
          queued_tasks: 2,
          active_sandboxes: 5,
          cost_today_usd: "18.40",
          error_rate_percent: 0.8,
        }),
      });
    });

    await page.goto("/");
    await expect(page.getByText("ADMIN MODE ACTIVE")).toBeVisible();
    await expect(page.getByText("Operations Overview")).toBeVisible();

    let killed = false;
    await page.route("**/v1/admin/tasks/task_1", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          id: "task_1",
          user_id: "usr_1",
          title: "Runaway analysis",
          status: killed ? "cancelled" : "running",
          cost_usd: "2.50",
          created_at: "2026-11-25T10:00:00Z",
          updated_at: "2026-11-25T10:05:00Z",
          messages: [],
          deliverables: [],
          steps: [],
        }),
      });
    });

    await page.route("**/v1/admin/tasks/task_1/kill", async (route) => {
      killed = true;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ task_id: "task_1", status: "cancelled", killed: true }),
      });
    });

    await page.goto("/tasks/task_1");
    await page.getByRole("button", { name: "Kill Task" }).click();
    await expect(page.getByText("cancelled")).toBeVisible();
  });
});
