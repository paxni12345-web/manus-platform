/**
 * Unit tests for apps/web/src/lib/format.ts.
 *
 * Covers USD money precision, byte sizes, durations, dates, and relative times in th and en locales.
 */

import { describe, expect, it } from "vitest";

import {
  formatBytes,
  formatDateTime,
  formatDuration,
  formatMoney,
  formatNumber,
  formatPercent,
  formatRelativeTime,
} from "@/lib/format";

describe("format helpers", () => {
  it("formats USD money strings including micro-costs and defaults safely", () => {
    expect(formatMoney("1.00", "en")).toBe("$1.00");
    expect(formatMoney("0.0025", "en")).toBe("$0.0025");
    expect(formatMoney("1234.5", "th")).toContain("1,234.50");
    expect(formatMoney("not-a-number", "en")).toBe("$0.00");
  });

  it("formats byte sizes across B, KB, MB, and GB boundaries", () => {
    expect(formatBytes(0, "en")).toBe("0 B");
    expect(formatBytes(-50, "th")).toBe("0 B");
    expect(formatBytes(512, "en")).toBe("512 B");
    expect(formatBytes(1536, "en")).toBe("1.5 KB");
    expect(formatBytes(5 * 1024 * 1024, "en")).toBe("5 MB");
    expect(formatBytes(2.5 * 1024 ** 3, "en")).toBe("2.5 GB");
  });

  it("formats durations in both Thai and English across ms, s, m, and h", () => {
    expect(formatDuration(450, "en")).toBe("450ms");
    expect(formatDuration(450, "th")).toBe("450 มิลลิวินาที");
    expect(formatDuration(2500, "en")).toBe("2.5s");
    expect(formatDuration(2500, "th")).toBe("2.5 วินาที");
    expect(formatDuration(1800, "en", "s")).toBe("30m");
    expect(formatDuration(1800, "th", "s")).toBe("30 นาที");
    expect(formatDuration(3900, "en", "s")).toBe("1h 5m");
    expect(formatDuration(3900, "th", "s")).toBe("1 ชม. 5 นาที");
  });

  it("formats ISO dates and relative times deterministically", () => {
    const base = new Date("2026-11-13T12:00:00Z");
    const fiveMinAgo = new Date("2026-11-13T11:55:00Z");

    expect(formatDateTime("invalid-date", "en")).toBe("-");
    expect(
      formatDateTime("2026-11-13T12:00:00Z", "en", { timeZone: "UTC", dateStyle: "medium" }),
    ).toContain("2026");

    expect(formatRelativeTime(fiveMinAgo, "en", base)).toContain("5");
    expect(formatRelativeTime(fiveMinAgo, "th", base)).toContain("5");
  });

  it("formats numbers and percentages", () => {
    expect(formatNumber(12345, "en")).toBe("12,345");
    expect(formatPercent(0.8, "en")).toBe("80%");
    expect(formatPercent(0.955, "th", 1)).toBe("95.5%");
  });
});
