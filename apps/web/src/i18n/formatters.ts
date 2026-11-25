/**
 * Locale-aware number, currency, date, time, and calendar formatters.
 *
 * Uses Buddhist Era (พ.ศ.) for Thai (`th`) and Gregorian for English (`en`).
 */

import { LOCALE_META, type Locale } from "./config";

export interface DateFormatOptions extends Intl.DateTimeFormatOptions {
  /** Use Thai digits (๐-๙) when formatting Thai dates. */
  readonly thaiDigits?: boolean;
}

function toDate(input: Date | number | string): Date {
  return input instanceof Date ? input : new Date(input);
}

function resolveIntlLocale(locale: Locale, thaiDigits = false): string {
  const base = LOCALE_META[locale].intlTag;
  if (locale !== "th") {
    return base;
  }
  return thaiDigits
    ? "th-TH-u-ca-buddhist-nu-thai"
    : "th-TH-u-ca-buddhist";
}

/** Format a number according to locale grouping and decimal conventions. */
export function formatNumber(
  value: number,
  locale: Locale,
  options?: Intl.NumberFormatOptions,
): string {
  return new Intl.NumberFormat(LOCALE_META[locale].intlTag, options).format(
    value,
  );
}

/** Format a monetary amount (defaults to THB for `th`, USD for `en`). */
export function formatCurrency(
  value: number,
  locale: Locale,
  currency?: string,
  options?: Intl.NumberFormatOptions,
): string {
  const resolvedCurrency = currency ?? (locale === "th" ? "THB" : "USD");
  return new Intl.NumberFormat(LOCALE_META[locale].intlTag, {
    style: "currency",
    currency: resolvedCurrency,
    ...options,
  }).format(value);
}

/** Format a date using Buddhist Era (พ.ศ.) for Thai and Gregorian for English. */
export function formatDate(
  input: Date | number | string,
  locale: Locale,
  options?: DateFormatOptions,
): string {
  const { thaiDigits = false, ...intlOptions } = options ?? {};
  const resolved = resolveIntlLocale(locale, thaiDigits);
  const formatted = new Intl.DateTimeFormat(resolved, {
    year: "numeric",
    month: "short",
    day: "numeric",
    ...intlOptions,
  }).format(toDate(input));
  return formatted;
}

/** Format a time of day for the given locale. */
export function formatTime(
  input: Date | number | string,
  locale: Locale,
  options?: DateFormatOptions,
): string {
  const { thaiDigits = false, ...intlOptions } = options ?? {};
  return new Intl.DateTimeFormat(resolveIntlLocale(locale, thaiDigits), {
    hour: "2-digit",
    minute: "2-digit",
    ...intlOptions,
  }).format(toDate(input));
}

/** Format both date and time using locale calendar rules. */
export function formatDateTime(
  input: Date | number | string,
  locale: Locale,
  options?: DateFormatOptions,
): string {
  const { thaiDigits = false, ...intlOptions } = options ?? {};
  return new Intl.DateTimeFormat(resolveIntlLocale(locale, thaiDigits), {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    ...intlOptions,
  }).format(toDate(input));
}

/** Format a relative time offset (e.g. "2 hours ago", "2 ชั่วโมงที่ผ่านมา"). */
export function formatRelativeTime(
  value: number,
  unit: Intl.RelativeTimeFormatUnit,
  locale: Locale,
  options?: Intl.RelativeTimeFormatOptions,
): string {
  return new Intl.RelativeTimeFormat(LOCALE_META[locale].intlTag, {
    numeric: "auto",
    ...options,
  }).format(value, unit);
}
