import { describe, expect, it } from "vitest";
import { formatPlural, selectPluralCategory, type PluralForms } from "./plural";

describe("i18n plural", () => {
  it("selects CLDR categories for 0, 1, 2, 5, 11, 21 across th, en, ar, ru, pl", () => {
    expect(
      [0, 1, 2, 5, 11, 21].map((n) => selectPluralCategory(n, "th")),
    ).toEqual(["other", "other", "other", "other", "other", "other"]);

    expect(
      [0, 1, 2, 5, 11, 21].map((n) => selectPluralCategory(n, "en")),
    ).toEqual(["other", "one", "other", "other", "other", "other"]);

    expect(
      [0, 1, 2, 5, 11, 100].map((n) => selectPluralCategory(n, "ar")),
    ).toEqual(["zero", "one", "two", "few", "many", "other"]);

    expect(
      [0, 1, 2, 5, 11, 21].map((n) => selectPluralCategory(n, "ru")),
    ).toEqual(["many", "one", "few", "many", "many", "one"]);

    expect(
      [0, 1, 2, 5, 11, 21].map((n) => selectPluralCategory(n, "pl")),
    ).toEqual(["many", "one", "few", "many", "many", "many"]);
  });

  it("formats plural templates with localized count", () => {
    const forms: PluralForms = {
      one: "{count} item",
      other: "{count} items",
    };
    expect(formatPlural(1, forms, "en")).toBe("1 item");
    expect(formatPlural(5, forms, "en")).toBe("5 items");
    expect(formatPlural(2, { other: "{count} รายการ" }, "th")).toBe(
      "2 รายการ",
    );
  });
});
