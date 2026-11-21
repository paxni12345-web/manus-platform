import { describe, expect, it } from "vitest";
import { countGraphemes, fontFamilies, typeScale } from "./typography";

describe("typography tokens for Thai and Latin", () => {
  it("uses Thai-compatible fonts before generic fallbacks", () => {
    expect(fontFamilies.sans).toContain("Noto Sans Thai");
    expect(fontFamilies.sans).toContain("Sarabun");
  });

  it("sets line-height >= 1.4 across all type scales to avoid clipping Thai tone marks", () => {
    for (const [size, token] of Object.entries(typeScale)) {
      expect(token.lineHeight, `scale ${size}`).toBeGreaterThanOrEqual(1.4);
    }
    expect(typeScale.base.lineHeight).toBeGreaterThanOrEqual(1.6);
  });

  it("counts Thai grapheme clusters accurately without splitting combining marks", () => {
    // "น้ำ" has น + ้ + ำ (3 UTF-16 code units, 1 extended grapheme cluster)
    expect("น้ำ".length).toBe(3);
    expect(countGraphemes("น้ำ")).toBe(1);
    // "ผู้ใหญ่" has 7 UTF-16 code units, 4 grapheme clusters (ผู้, ใ, ห, ญ่)
    expect(countGraphemes("ผู้ใหญ่")).toBe(4);
    expect(countGraphemes("สวัสดี")).toBe(4);
    expect(countGraphemes("")).toBe(0);
  });
});
