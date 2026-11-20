/**
 * Locale-aware formatting helpers for money (USD), file sizes, durations, and dates (th/en).
 *
 * Purpose: Provide deterministic Intl-based formatters consumed by TaskList, BudgetMeter, and FileViewer.
 */

import type { Money, UtcDateTime } from "@agent/contracts";

import { DEFAULT_LOCALE, LOCALE_META, type Locale } from "@/i18n/config";

function intlLocaleTag(locale: Locale): string {
  return LOCALE_META[locale]?.intlTag ?? LOCALE_META[DEFAULT_LOCALE].intlTag;
}

/** Format a USD decimal string or number (e.g., "1.00" -> "$1.00", "0.0025" -> "$0.0025"). */
export function formatMoney(
  amount: Money | number,
  locale: Locale = DEFAULT_LOCALE,
  options: { minimumFractionDigits?: number; maximumFractionDigits?: number } = {},
): string {
  const numeric = typeof amount === "number" ? amount : Number.parseFloat(amount);
  const safe = Number.isFinite(numeric) ? numeric : 0;
  const abs = Math.abs(safe);
  const defaultMaxDecimals = abs > 0 && abs < 0.01 ? 4 : 2;

  return new Intl.NumberFormat(intlLocaleTag(locale), {
    style: "currency",
    currency: "USD",
    currencyDisplay: "narrowSymbol",
    minimumFractionDigits: options.minimumFractionDigits ?? 2,
    maximumFractionDigits: options.maximumFractionDigits ?? defaultMaxDecimals,
  }).format(safe);
}

/** Format a byte count into human-readable units (B, KB, MB, GB, TB). */
export function formatBytes(bytes: number, locale: Locale = DEFAULT_LOCALE): string {
  if (!Number.isFinite(bytes) || bytes <= 0) {
    return "0 B";
  }
  const units = ["B", "KB", "MB", "GB", "TB"] as const;
  const exponent = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const value = bytes / 1024 ** exponent;
  const unit = units[exponent] ?? "B";
  const formatted = new Intl.NumberFormat(intlLocaleTag(locale), {
    maximumFractionDigits: exponent === 0 ? 0 : value >= 100 ? 0 : 1,
  }).format(value);
  return `${formatted} ${unit}`;
}

/** Format a duration in milliseconds or seconds into localized Thai/English text. */
export function formatDuration(
  value: number,
  locale: Locale = DEFAULT_LOCALE,
  unit: "ms" | "s" = "ms",
): string {
  const totalMs = !Number.isFinite(value) || value < 0 ? 0 : unit === "s" ? value * 1000 : value;

  if (totalMs < 1000) {
    const roundedMs = Math.round(totalMs);
    return locale === "th" ? `${roundedMs} มิลลิวินาที` : `${roundedMs}ms`;
  }

  const totalSeconds = totalMs / 1000;
  if (totalSeconds < 60) {
    const secs = totalSeconds >= 10 ? Math.round(totalSeconds) : Number(totalSeconds.toFixed(1));
    return locale === "th" ? `${secs} วินาที` : `${secs}s`;
  }

  const wholeSeconds = Math.floor(totalSeconds);
  const hours = Math.floor(wholeSeconds / 3600);
  const minutes = Math.floor((wholeSeconds % 3600) / 60);
  const seconds = wholeSeconds % 60;

  if (hours > 0) {
    if (locale === "th") {
      return minutes > 0 ? `${hours} ชม. ${minutes} นาที` : `${hours} ชม.`;
    }
    return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  }
  if (locale === "th") {
    return seconds > 0 ? `${minutes} นาที ${seconds} วินาที` : `${minutes} นาที`;
  }
  return seconds > 0 ? `${minutes}m ${seconds}s` : `${minutes}m`;
}

/** Format an ISO-8601 UTC timestamp or Date for Thai or English display. */
export function formatDateTime(
  input: UtcDateTime | Date | number,
  locale: Locale = DEFAULT_LOCALE,
  options: Intl.DateTimeFormatOptions = { dateStyle: "medium", timeStyle: "short" },
): string {
  const date = input instanceof Date ? input : new Date(input);
  if (Number.isNaN(date.getTime())) {
    return "-";
  }
  return new Intl.DateTimeFormat(intlLocaleTag(locale), options).format(date);
}

/** Format relative time (e.g., "5 minutes ago" / "5 นาทีที่ผ่านมา") deterministically. */
export function formatRelativeTime(
  input: UtcDateTime | Date | number,
  locale: Locale = DEFAULT_LOCALE,
  now: Date = new Date(),
): string {
  const target = input instanceof Date ? input : new Date(input);
  if (Number.isNaN(target.getTime())) {
    return "-";
  }
  const diffSeconds = Math.round((target.getTime() - now.getTime()) / 1000);
  const rtf = new Intl.RelativeTimeFormat(intlLocaleTag(locale), { numeric: "auto" });
  const abs = Math.abs(diffSeconds);

  if (abs < 60) {
    return rtf.format(diffSeconds, "second");
  }
  const diffMinutes = Math.round(diffSeconds / 60);
  if (Math.abs(diffMinutes) < 60) {
    return rtf.format(diffMinutes, "minute");
  }
  const diffHours = Math.round(diffSeconds / 3600);
  if (Math.abs(diffHours) < 24) {
    return rtf.format(diffHours, "hour");
  }
  const diffDays = Math.round(diffSeconds / 86400);
  return rtf.format(diffDays, "day");
}

/** Format a number with locale-specific grouping separators. */
export function formatNumber(
  value: number,
  locale: Locale = DEFAULT_LOCALE,
  options?: Intl.NumberFormatOptions,
): string {
  if (!Number.isFinite(value)) {
    return "0";
  }
  return new Intl.NumberFormat(intlLocaleTag(locale), options).format(value);
}

/** Format a fraction (0..1) as a localized percentage string. */
export function formatPercent(
  ratio: number,
  locale: Locale = DEFAULT_LOCALE,
  maximumFractionDigits = 0,
): string {
  const safe = Number.isFinite(ratio) ? ratio : 0;
  return new Intl.NumberFormat(intlLocaleTag(locale), {
    style: "percent",
    maximumFractionDigits,
  }).format(safe);
}
