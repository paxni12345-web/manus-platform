import { describe, expect, it } from "vitest";
import {
  getPublicLocales,
  isLocaleReviewed,
  type LocaleReviewFlag,
} from "./reviewed_flags";

describe("i18n reviewed_flags", () => {
  const flags: LocaleReviewFlag[] = [
    { locale: "th", reviewed: true, reviewer: "native-th" },
    { locale: "en", reviewed: true, reviewer: "native-en" },
    { locale: "ja", reviewed: false },
  ];

  it("hides unreviewed locales from public selector", () => {
    expect(getPublicLocales(flags, ["th", "en", "ja"])).toEqual(["th", "en"]);
    expect(isLocaleReviewed("ja", flags)).toBe(false);
    expect(isLocaleReviewed("th", flags)).toBe(true);
  });
});
