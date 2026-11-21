import { describe, expect, it } from "vitest";
import { formatCronHuman, getNextCronRuns, isValidCron } from "./cron-human";

describe("cron-human", () => {
  it("validates 5-field cron expressions", () => {
    expect(isValidCron("0 9 * * *")).toBe(true);
    expect(isValidCron("*/15 * * * 1")).toBe(true);
    expect(isValidCron("invalid")).toBe(false);
    expect(isValidCron("99 9 * * *")).toBe(false);
  });

  it("formats common expressions in Thai and English", () => {
    expect(formatCronHuman("0 9 * * *", "th")).toBe("ทุกวัน เวลา 09:00");
    expect(formatCronHuman("0 9 * * *", "en")).toBe("Every day at 09:00");
    expect(formatCronHuman("*/5 * * * *", "en")).toBe("Every 5 minutes");
  });

  it("computes next 5 runs accurately across DST spring-forward", () => {
    // 2025-03-09 in America/New_York springs forward from 01:59 EST to 03:00 EDT.
    // A cron at 02:30 does not exist on 2025-03-09, so that day is skipped cleanly.
    const start = new Date("2025-03-08T00:00:00Z");
    const runs = getNextCronRuns("30 2 * * *", 5, "America/New_York", start);
    expect(runs).toHaveLength(5);
    const days = runs.map((d) =>
      new Intl.DateTimeFormat("en-CA", { timeZone: "America/New_York" }).format(d),
    );
    expect(days).toEqual([
      "2025-03-08",
      "2025-03-10",
      "2025-03-11",
      "2025-03-12",
      "2025-03-13",
    ]);
  });
});
