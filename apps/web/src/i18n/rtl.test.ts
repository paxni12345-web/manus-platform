import { describe, expect, it } from "vitest";

import {
  flipLogicalSide,
  getTextDirection,
  isRtlLocale,
  logicalSpacingClass,
  normalizeBaseLocale,
} from "./rtl";

describe("rtl helpers", () => {
  it("identifies Arabic and regional RTL tags as rtl", () => {
    expect(isRtlLocale("ar")).toBe(true);
    expect(isRtlLocale("ar-SA")).toBe(true);
    expect(isRtlLocale("he")).toBe(true);
    expect(getTextDirection("ar")).toBe("rtl");
  });

  it("keeps Thai, English, and Latin/CJK locales as ltr", () => {
    expect(isRtlLocale("th")).toBe(false);
    expect(isRtlLocale("en")).toBe(false);
    expect(isRtlLocale("pt-BR")).toBe(false);
    expect(getTextDirection("th")).toBe("ltr");
    expect(normalizeBaseLocale("pt-BR")).toBe("pt");
  });

  it("flips logical start/end and formats logical spacing classes", () => {
    expect(flipLogicalSide("start", "th")).toBe("left");
    expect(flipLogicalSide("end", "th")).toBe("right");
    expect(flipLogicalSide("start", "ar")).toBe("right");
    expect(flipLogicalSide("end", "ar")).toBe("left");
    expect(logicalSpacingClass("m", "s", 4)).toBe("ms-4");
    expect(logicalSpacingClass("p", "e", 2)).toBe("pe-2");
  });
});
