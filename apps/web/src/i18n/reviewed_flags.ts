/**
 * Per-locale review flag reader for gating public language selectors.
 *
 * Unreviewed locales remain hidden from public UI selectors.
 */

import { LOCALES, type Locale } from "./config";

export interface LocaleReviewFlag {
  readonly locale: string;
  readonly reviewed: boolean;
  readonly reviewer?: string;
  readonly reviewedAt?: string;
}

/** Return only locales marked `reviewed: true`, preserving candidate order. */
export function getPublicLocales<T extends string = Locale>(
  flags: readonly LocaleReviewFlag[],
  candidates: readonly T[] = LOCALES as readonly T[],
): T[] {
  const reviewedSet = new Set(
    flags.filter((f) => f.reviewed).map((f) => f.locale),
  );
  return candidates.filter((loc) => reviewedSet.has(loc));
}

/** Check whether a specific locale is approved for public selection. */
export function isLocaleReviewed(
  locale: string,
  flags: readonly LocaleReviewFlag[],
): boolean {
  return flags.some((f) => f.locale === locale && f.reviewed);
}
