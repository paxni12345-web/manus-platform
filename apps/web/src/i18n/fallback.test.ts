import { describe, expect, it, vi } from "vitest";
import { buildFallbackChain, translateWithFallback } from "./fallback";

describe("i18n fallback", () => {
  it("builds zh-TW -> zh-CN -> en fallback chain", () => {
    expect(buildFallbackChain("zh-TW")).toEqual(["zh-TW", "zh-CN", "en"]);
    expect(buildFallbackChain("th-TH")).toEqual(["th-TH", "th", "en"]);
  });

  it("falls back to secondary locale and records missing key", () => {
    const onMissing = vi.fn();
    const catalogs = {
      "zh-TW": {},
      "zh-CN": { common: { greeting: "你好，{name}" } },
      en: { common: { greeting: "Hello, {name}" } },
    };

    const text = translateWithFallback("common.greeting", catalogs, "zh-TW", {
      params: { name: "Iris" },
      onMissing,
    });
    expect(text).toBe("你好，Iris");
    expect(onMissing).toHaveBeenCalledWith("common.greeting", "zh-TW");
  });

  it("never exposes raw dot-path keys when missing in all catalogs", () => {
    const onMissing = vi.fn();
    const text = translateWithFallback(
      "billing.invoice_download_button",
      { en: {} },
      "th",
      { onMissing },
    );
    expect(text).not.toBe("billing.invoice_download_button");
    expect(text).toBe("Invoice download button");
    expect(onMissing).toHaveBeenCalledWith("billing.invoice_download_button", "th");
  });
});
