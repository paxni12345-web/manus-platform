import { describe, expect, it } from "vitest";
import { checkAllLocaleParity, diffMessageTrees } from "./check-keys";

describe("i18n check-keys", () => {
  it("has 100% key and placeholder parity across all 7 base locales and ext locales", () => {
    const result = checkAllLocaleParity();
    for (const report of result.reports) {
      expect(report.missingKeys, `${report.locale} missing`).toEqual([]);
      expect(report.extraKeys, `${report.locale} extra`).toEqual([]);
      expect(report.placeholderMismatches, `${report.locale} placeholders`).toEqual([]);
    }
    expect(result.ok).toBe(true);
  });

  it("detects missing keys, extra keys, and placeholder mismatches", () => {
    const ref = { a: "Hello {name}", b: "World" };
    const tgt = { a: "Hi {user}", c: "Extra" };
    const diff = diffMessageTrees("test", ref, tgt);
    expect(diff.ok).toBe(false);
    expect(diff.missingKeys).toEqual(["b"]);
    expect(diff.extraKeys).toEqual(["c"]);
    expect(diff.placeholderMismatches).toEqual(["a"]);
  });
});
