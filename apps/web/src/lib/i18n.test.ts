/**
 * Unit tests for apps/web/src/lib/i18n.ts and th/en message parity.
 *
 * Verifies 100% recursive key/placeholder parity between th.json and en.json,
 * missing-key fallback to English, pluralization rules, and locale defaults.
 */

import { describe, expect, it } from "vitest";

import { DEFAULT_LOCALE, LOCALES, normalizeLocale, resolvePreferredLocale } from "@/i18n/config";
import enMessages from "@/i18n/messages/en.json";
import thMessages from "@/i18n/messages/th.json";
import {
  collectMessageKeys,
  createTranslator,
  findKeyParityDiff,
  getMessages,
  pluralize,
  resolveMessage,
  t,
  type MessageTree,
} from "@/lib/i18n";

describe("i18n configuration and message parity", () => {
  it("uses Thai ('th') as default locale and supports 'th' and 'en'", () => {
    expect(DEFAULT_LOCALE).toBe("th");
    expect(LOCALES).toEqual(["th", "en"]);
    expect(normalizeLocale("th-TH")).toBe("th");
    expect(normalizeLocale("en-US")).toBe("en");
    expect(normalizeLocale("fr-FR")).toBe("th");
    expect(resolvePreferredLocale("en-US,en;q=0.9,th;q=0.8")).toBe("en");
    expect(resolvePreferredLocale("en-US", "th")).toBe("th");
    expect(resolvePreferredLocale(undefined, undefined)).toBe("th");
  });

  it("maintains 100% recursive key, type, and placeholder parity between th.json and en.json", () => {
    const diff = findKeyParityDiff(thMessages, enMessages);
    expect(diff.missingInTarget).toEqual([]);
    expect(diff.extraInTarget).toEqual([]);
    expect(diff.typeMismatches).toEqual([]);
    expect(diff.placeholderMismatches).toEqual([]);

    const thKeys = collectMessageKeys(thMessages);
    const enKeys = collectMessageKeys(enMessages);
    expect(thKeys.length).toBeGreaterThan(50);
    expect(thKeys).toEqual(enKeys);
  });

  it("translates keys in Thai and English and exposes dictionary by locale", () => {
    expect(getMessages("th")).toBe(thMessages);
    expect(getMessages("en")).toBe(enMessages);
    expect(t("nav.home", "th")).toBe("หน้าหลัก");
    expect(t("nav.home", "en")).toBe("Home");
    expect(t("task.budget.warning80", "en", { pct: 80, spent: "$0.80", limit: "$1.00" })).toBe(
      "Budget reached 80% of limit ($0.80 / $1.00)",
    );
  });

  it("falls back to English ('en') when a key is missing in Thai ('th')", () => {
    const partialOverrides: Partial<Record<"th" | "en", MessageTree>> = {
      th: { section: { existing: "มีอยู่" } },
      en: { section: { existing: "Existing", onlyInEn: "English fallback {name}" } },
    };

    expect(resolveMessage("section.onlyInEn", "th", partialOverrides)).toBe(
      "English fallback {name}",
    );
    const translateTh = createTranslator("th", partialOverrides);
    expect(translateTh("section.onlyInEn", { name: "Manus" })).toBe("English fallback Manus");
    expect(translateTh("section.doesNotExist")).toBe("section.doesNotExist");
  });

  it("formats ICU plurals and pluralize() helper for both Thai and English", () => {
    expect(t("plurals.stepsCount", "en", { count: 0 })).toBe("No steps");
    expect(t("plurals.stepsCount", "en", { count: 1 })).toBe("1 step");
    expect(t("plurals.stepsCount", "en", { count: 5 })).toBe("5 steps");
    expect(t("plurals.stepsCount", "th", { count: 5 })).toBe("5 ขั้นตอน");

    const forms = { zero: "No items", one: "1 item", other: "{count} items" };
    expect(pluralize("en", 0, forms)).toBe("No items");
    expect(pluralize("en", 1, forms)).toBe("1 item");
    expect(pluralize("en", 3, forms)).toBe("3 items");
    expect(pluralize("th", 2, { zero: "ไม่มี", other: "{count} รายการ" })).toBe("2 รายการ");
  });
});
