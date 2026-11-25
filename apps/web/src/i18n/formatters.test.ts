import { describe, expect, it } from "vitest";
import {
  formatCurrency,
  formatDate,
  formatDateTime,
  formatNumber,
  formatRelativeTime,
  formatTime,
} from "./formatters";

describe("i18n formatters", () => {
  it("formats numbers with grouping and decimals", () => {
    expect(formatNumber(1234.5, "th")).toBe("1,234.5");
    expect(formatNumber(1234.5, "en")).toBe("1,234.5");
  });

  it("formats THB currency with ฿ symbol for Thai", () => {
    const thb = formatCurrency(1234.5, "th", "THB", {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    });
    expect(thb).toContain("฿");
    expect(thb).toContain("1,234.5");

    const usd = formatCurrency(1234.5, "en", "USD");
    expect(usd).toContain("$");
    expect(usd).toContain("1,234.50");
  });

  it("formats Thai dates in Buddhist Era (พ.ศ.) and supports Thai digits", () => {
    const sample = new Date(Date.UTC(2026, 4, 15, 10, 30));
    const thStandard = formatDate(sample, "th", { timeZone: "UTC" });
    expect(thStandard).toContain("2569");

    const thDigits = formatDate(sample, "th", {
      timeZone: "UTC",
      thaiDigits: true,
    });
    expect(thDigits).toContain("๒๕๖๙");

    const enDate = formatDate(sample, "en", { timeZone: "UTC" });
    expect(enDate).toContain("2026");
  });

  it("formats time, datetime, and relative time", () => {
    const sample = new Date(Date.UTC(2026, 4, 15, 10, 30));
    expect(formatTime(sample, "en", { timeZone: "UTC" })).toContain("10:30");
    expect(formatDateTime(sample, "th", { timeZone: "UTC" })).toContain("2569");
    expect(formatRelativeTime(-1, "day", "en")).toBe("yesterday");
  });
});
