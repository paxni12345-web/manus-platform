/**
 * Locale-aware formatting helpers for money (USD), file sizes, durations, and timestamps (th/en).
 */

import type { Locale, Money, UtcDateTime } from "@agent/contracts";

export const DEFAULT_LOCALE: Locale = "th";

function intlTag(locale: Locale): string {
  return locale === "th" ? "th-TH" : "en-US";
}

export function formatMoney(
  amount: Money | number,
  locale: Locale = DEFAULT_LOCALE,
): string {
  const numeric = typeof amount === "number" ? amount : Number.parseFloat(amount);
  const safe = Number.isFinite(numeric) ? numeric : 0;
  const abs = Math.abs(safe);
  const maxDecimals = abs > 0 && abs < 0.01 ? 4 : 2;

  return new Intl.NumberFormat(intlTag(locale), {
    style: "currency",
    currency: "USD",
    currencyDisplay: "narrowSymbol",
    minimumFractionDigits: 2,
    maximumFractionDigits: maxDecimals,
  }).format(safe);
}

export function formatBytes(bytes: number, locale: Locale = DEFAULT_LOCALE): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"] as const;
  const exp = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** exp;
  const formatted = new Intl.NumberFormat(intlTag(locale), {
    maximumFractionDigits: exp === 0 ? 0 : value >= 100 ? 0 : 1,
  }).format(value);
  return `${formatted} ${units[exp] ?? "B"}`;
}

export function formatDuration(
  value: number,
  locale: Locale = DEFAULT_LOCALE,
  unit: "ms" | "s" = "ms",
): string {
  const totalMs = !Number.isFinite(value) || value < 0 ? 0 : unit === "s" ? value * 1000 : value;
  if (totalMs < 1000) {
    const ms = Math.round(totalMs);
    return locale === "th" ? `${ms} มิลลิวินาที` : `${ms}ms`;
  }
  const totalSeconds = Math.floor(totalMs / 1000);
  if (totalSeconds < 60) {
    return locale === "th" ? `${totalSeconds} วินาที` : `${totalSeconds}s`;
  }
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  if (minutes < 60) {
    return locale === "th"
      ? seconds > 0
        ? `${minutes} นาที ${seconds} วินาที`
        : `${minutes} นาที`
      : seconds > 0
        ? `${minutes}m ${seconds}s`
        : `${minutes}m`;
  }
  const hours = Math.floor(minutes / 60);
  const remMin = minutes % 60;
  return locale === "th"
    ? remMin > 0
      ? `${hours} ชม. ${remMin} นาที`
      : `${hours} ชม.`
    : remMin > 0
      ? `${hours}h ${remMin}m`
      : `${hours}h`;
}

export function formatDateTime(
  input: UtcDateTime | Date | number,
  locale: Locale = DEFAULT_LOCALE,
): string {
  const date = input instanceof Date ? input : new Date(input);
  if (Number.isNaN(date.getTime())) return "-";
  return new Intl.DateTimeFormat(intlTag(locale), {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function formatRelativeTime(
  input: UtcDateTime | Date | number,
  locale: Locale = DEFAULT_LOCALE,
  now: Date = new Date(),
): string {
  const target = input instanceof Date ? input : new Date(input);
  if (Number.isNaN(target.getTime())) return "-";
  const diffSeconds = Math.round((target.getTime() - now.getTime()) / 1000);
  const abs = Math.abs(diffSeconds);
  const rtf = new Intl.RelativeTimeFormat(intlTag(locale), { numeric: "auto" });

  if (abs < 60) return rtf.format(diffSeconds, "second");
  const diffMinutes = Math.round(diffSeconds / 60);
  if (Math.abs(diffMinutes) < 60) return rtf.format(diffMinutes, "minute");
  const diffHours = Math.round(diffSeconds / 3600);
  if (Math.abs(diffHours) < 24) return rtf.format(diffHours, "hour");
  const diffDays = Math.round(diffSeconds / 86400);
  return rtf.format(diffDays, "day");
}
