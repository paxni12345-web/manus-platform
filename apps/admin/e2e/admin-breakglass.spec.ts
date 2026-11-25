import { expect, test } from "@playwright/test";

function encodeAdminCookie(): string {
  return Buffer.from(
    JSON.stringify({ sub: "admin_1", email: "ops@manus.local", role: "admin" }),
    "utf-8",
  ).toString("base64url");
}

test.describe("Admin Break-Glass Audit Flow", () => {
  test("requires audit reason to unmask PII and records audit entry", async ({ page, context }) => {
    await context.addCookies([
      {
        name: "manus_admin_session",
        value: encodeAdminCookie(),
        domain: "127.0.0.1",
        path: "/",
      },
    ]);

    await page.route("**/v1/admin/users*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          items: [
            {
              id: "usr_123",
              email: "alice.wonderland@example.com",
              name: "Alice",
              plan: "pro",
              credits_usd: "40.00",
              status: "active",
              created_at: "2026-11-01T00:00:00Z",
            },
          ],
        }),
      });
    });

    let breakGlassReason = "";
    await page.route("**/v1/admin/users/usr_123/break-glass", async (route) => {
      const body = route.request().postDataJSON() as { reason: string };
      breakGlassReason = body.reason;
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          grant_id: "bg_1",
          user_id: "usr_123",
          expires_at: "2026-11-25T12:00:00Z",
          audit_id: "aud_bg_1",
        }),
      });
    });

    await page.goto("/users");
    await page.getByRole("button", { name: "Inspect" }).click();

    await expect(page.getByTestId("user-drawer-email")).toHaveText("al***@example.com");
    await page.getByRole("button", { name: "Request Break-Glass" }).click();

    const grantBtn = page.getByRole("button", { name: "Grant Break-Glass Access" });
    await expect(grantBtn).toBeDisabled();

    await page.getByLabel(/Audit Reason/i).fill("SEC-771 investigating abuse ticket");
    await expect(grantBtn).toBeEnabled();
    await grantBtn.click();

    expect(breakGlassReason).toBe("SEC-771 investigating abuse ticket");
    await expect(page.getByTestId("user-drawer-email")).toHaveText("alice.wonderland@example.com");
  });
});
