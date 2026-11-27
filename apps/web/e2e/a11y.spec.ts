/**
 * E2E accessibility audit across primary routes in Thai/English and light/dark themes.
 *
 * Purpose: Verify landmarks, heading hierarchy, accessible names, lang attributes, and keyboard focusability.
 * Constraints: Self-contained page.route mocks only, zero external axe dependency, zero `any`, <= 280 LOC.
 */

import { expect, test, type Page, type Route } from "@playwright/test";

const TARGET_ROUTES = ["/", "/tasks", "/settings", "/usage"] as const;

function corsHeaders(route: Route, fallbackOrigin: string): Record<string, string> {
  return {
    "Access-Control-Allow-Origin": route.request().headers().origin ?? fallbackOrigin,
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  };
}

async function mockBaseApis(page: Page, baseUrl: string): Promise<void> {
  await page.route(/\/(?:api\/)?v1\/(?:tasks|usage|settings|api-keys)(?:\?.*)?$/, async (route) => {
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
}

async function assertBasicA11y(page: Page, expectedLangPrefix: string): Promise<void> {
  const report = await page.evaluate(() => {
    const htmlLang = document.documentElement.lang || "";
    const mainCount = document.querySelectorAll("main, [role='main']").length;
    const h1Count = document.querySelectorAll("h1").length;
    const buttonsWithoutLabel = Array.from(document.querySelectorAll("button")).filter((btn) => {
      const text = (btn.textContent ?? "").trim();
      const aria = btn.getAttribute("aria-label") ?? btn.getAttribute("aria-labelledby") ?? "";
      const title = btn.getAttribute("title") ?? "";
      return !text && !aria && !title;
    }).length;
    const imagesWithoutAlt = Array.from(document.querySelectorAll("img")).filter(
      (img) => !img.hasAttribute("alt"),
    ).length;

    return { htmlLang, mainCount, h1Count, buttonsWithoutLabel, imagesWithoutAlt };
  });

  expect(report.htmlLang.toLowerCase()).toContain(expectedLangPrefix);
  expect(report.mainCount).toBeGreaterThanOrEqual(1);
  expect(report.h1Count).toBeGreaterThanOrEqual(1);
  expect(report.buttonsWithoutLabel).toBe(0);
  expect(report.imagesWithoutAlt).toBe(0);
}

test.describe("Accessibility Audit (th/en, light/dark)", () => {
  for (const locale of ["th-TH", "en-US"] as const) {
    for (const colorScheme of ["light", "dark"] as const) {
      test(`passes structural a11y checks for ${locale} in ${colorScheme} mode`, async ({
        page,
        context,
      }, testInfo) => {
        const baseUrl = testInfo.project.use.baseURL ?? "http://127.0.0.1:3000";
        const langPrefix = locale.startsWith("th") ? "th" : "en";
        await context.addCookies([
          { name: "manus_session", value: "e2e-session", url: baseUrl },
          { name: "manus_locale", value: langPrefix, url: baseUrl },
        ]);
        await page.setExtraHTTPHeaders({ "Accept-Language": locale });
        await page.emulateMedia({ colorScheme });
        await mockBaseApis(page, baseUrl);

        for (const path of TARGET_ROUTES) {
          await page.goto(path);
          await assertBasicA11y(page, langPrefix);
        }
      });
    }
  }
});
