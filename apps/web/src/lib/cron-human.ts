/**
 * Thai/English cron expression formatter and timezone-aware next-5 run calculator.
 *
 * Purpose: Format 5-field cron expressions into human-readable Thai/English text
 * and compute upcoming run timestamps accurately across DST boundaries.
 */

import type { Locale } from "@/i18n/config";

interface ParsedCron {
  readonly minute: Set<number>;
  readonly hour: Set<number>;
  readonly dayOfMonth: Set<number>;
  readonly month: Set<number>;
  readonly dayOfWeek: Set<number>;
}

function parseField(field: string, min: number, max: number): Set<number> | null {
  const out = new Set<number>();
  for (const part of field.split(",")) {
    const trimmed = part.trim();
    if (!trimmed) return null;
    const [rangePart, stepPart] = trimmed.split("/");
    const step = stepPart ? Number.parseInt(stepPart, 10) : 1;
    if (!Number.isInteger(step) || step <= 0) return null;

    let start = min;
    let end = max;
    if (rangePart && rangePart !== "*") {
      if (rangePart.includes("-")) {
        const [a, b] = rangePart.split("-");
        start = Number.parseInt(a ?? "", 10);
        end = Number.parseInt(b ?? "", 10);
      } else {
        start = Number.parseInt(rangePart, 10);
        end = stepPart ? max : start;
      }
    }
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < min || end > max || start > end) {
      return null;
    }
    for (let v = start; v <= end; v += step) {
      out.add(v);
    }
  }
  return out.size > 0 ? out : null;
}

/** Parse a 5-field cron expression, returning null if invalid. */
export function parseCron(expr: string): ParsedCron | null {
  const fields = expr.trim().split(/\s+/);
  if (fields.length !== 5) return null;
  const [m, h, dom, mon, dow] = fields as [string, string, string, string, string];
  const minute = parseField(m, 0, 59);
  const hour = parseField(h, 0, 23);
  const dayOfMonth = parseField(dom, 1, 31);
  const month = parseField(mon, 1, 12);
  const dayOfWeek = parseField(dow, 0, 6);
  if (!minute || !hour || !dayOfMonth || !month || !dayOfWeek) return null;
  return { minute, hour, dayOfMonth, month, dayOfWeek };
}

/** Validate a 5-field cron expression. */
export function isValidCron(expr: string): boolean {
  return parseCron(expr) !== null;
}

function getZonedParts(date: Date, timeZone: string) {
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone,
    year: "numeric",
    month: "numeric",
    day: "numeric",
    hour: "numeric",
    minute: "numeric",
    weekday: "short",
    hour12: false,
  });
  const parts = fmt.formatToParts(date);
  const getNum = (t: string) => Number.parseInt(parts.find((p) => p.type === t)?.value ?? "0", 10);
  const wdStr = parts.find((p) => p.type === "weekday")?.value ?? "Sun";
  const wdMap: Record<string, number> = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };
  const hourVal = getNum("hour") % 24;
  return {
    minute: getNum("minute"),
    hour: hourVal,
    day: getNum("day"),
    month: getNum("month"),
    weekday: wdMap[wdStr] ?? 0,
  };
}

/** Compute the next N run dates for a cron expression in a given IANA timezone (DST-safe). */
export function getNextCronRuns(
  expr: string,
  count = 5,
  timeZone = "Asia/Bangkok",
  fromDate: Date = new Date(),
): Date[] {
  const parsed = parseCron(expr);
  if (!parsed || count <= 0) return [];

  const results: Date[] = [];
  const cursorMs = Math.floor(fromDate.getTime() / 60_000) * 60_000 + 60_000;
  const maxSteps = 60 * 24 * 366;

  for (let i = 0; i < maxSteps && results.length < count; i += 1) {
    const candidate = new Date(cursorMs + i * 60_000);
    const p = getZonedParts(candidate, timeZone);
    if (
      parsed.minute.has(p.minute) &&
      parsed.hour.has(p.hour) &&
      parsed.dayOfMonth.has(p.day) &&
      parsed.month.has(p.month) &&
      parsed.dayOfWeek.has(p.weekday)
    ) {
      results.push(candidate);
    }
  }
  return results;
}

/** Format a 5-field cron expression into human-readable Thai or English text. */
export function formatCronHuman(expr: string, locale: Locale = "th"): string {
  const fields = expr.trim().split(/\s+/);
  if (fields.length !== 5 || !isValidCron(expr)) {
    return locale === "th" ? "รูปแบบ Cron ไม่ถูกต้อง" : "Invalid cron expression";
  }
  const [m, h, dom, mon, dow] = fields as [string, string, string, string, string];
  const pad = (v: string) => v.padStart(2, "0");

  if (m === "*" && h === "*" && dom === "*" && mon === "*" && dow === "*") {
    return locale === "th" ? "ทุกนาที" : "Every minute";
  }
  if (m.startsWith("*/") && h === "*" && dom === "*" && mon === "*" && dow === "*") {
    const step = m.slice(2);
    return locale === "th" ? `ทุก ${step} นาที` : `Every ${step} minutes`;
  }
  if (/^\d+$/.test(m) && /^\d+$/.test(h) && dom === "*" && mon === "*" && dow === "*") {
    const time = `${pad(h)}:${pad(m)}`;
    return locale === "th" ? `ทุกวัน เวลา ${time}` : `Every day at ${time}`;
  }
  if (/^\d+$/.test(m) && /^\d+$/.test(h) && dom === "*" && mon === "*" && /^\d+$/.test(dow)) {
    const thDays = ["อาทิตย์", "จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์"];
    const enDays = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    const idx = Number.parseInt(dow, 10);
    const time = `${pad(h)}:${pad(m)}`;
    return locale === "th"
      ? `ทุกวัน${thDays[idx] ?? dow} เวลา ${time}`
      : `Every ${enDays[idx] ?? dow} at ${time}`;
  }
  if (/^\d+$/.test(m) && /^\d+$/.test(h) && /^\d+$/.test(dom) && mon === "*" && dow === "*") {
    const time = `${pad(h)}:${pad(m)}`;
    return locale === "th" ? `ทุกวันที่ ${dom} เวลา ${time}` : `Monthly on day ${dom} at ${time}`;
  }
  return locale === "th" ? `กำหนดเอง (${expr.trim()})` : `Custom (${expr.trim()})`;
}
