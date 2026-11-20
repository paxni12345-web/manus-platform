/**
 * Internationalization locale configuration for @agent/web.
 *
 * Purpose: Define supported locales ("th" default, "en" switchable), cookie key, and locale negotiation helpers.
 * Aligns with ADR-009 and @agent/contracts Locale type.
 */

import type { Locale } from "@agent/contracts";

export type { Locale };

export const LOCALES: readonly Locale[] = ["th", "en"] as const;
export const DEFAULT_LOCALE: Locale = "th";
export const FALLBACK_LOCALE: Locale = "en";
export const LOCALE_COOKIE_NAME = "manus_locale";

export interface LocaleMetadata {
  readonly code: Locale;
  readonly nativeName: string;
  readonly englishName: string;
  readonly htmlLang: string;
  readonly intlTag: string;
}

export const LOCALE_META: Readonly<Record<Locale, LocaleMetadata>> = {
  th: {
    code: "th",
    nativeName: "ไทย",
    englishName: "Thai",
    htmlLang: "th",
    intlTag: "th-TH",
  },
  en: {
    code: "en",
    nativeName: "English",
    englishName: "English",
    htmlLang: "en",
    intlTag: "en-US",
  },
};

/** Type guard verifying whether an unknown value is a supported Locale ("th" | "en"). */
export function isLocale(value: unknown): value is Locale {
  return value === "th" || value === "en";
}

/** Normalize raw locale strings (e.g., "th-TH", "en_US") to supported Locale, defaulting to "th". */
export function normalizeLocale(value: string | null | undefined): Locale {
  if (!value) {
    return DEFAULT_LOCALE;
  }
  const base = value.trim().toLowerCase().split(/[-_]/)[0];
  return isLocale(base) ? base : DEFAULT_LOCALE;
}

/** Resolve preferred locale from explicit cookie value first, then Accept-Language header, else "th". */
export function resolvePreferredLocale(
  acceptLanguage: string | null | undefined,
  cookieLocale?: string | null,
): Locale {
  if (cookieLocale) {
    const baseCookie = cookieLocale.trim().toLowerCase().split(/[-_]/)[0];
    if (isLocale(baseCookie)) {
      return baseCookie;
    }
  }
  if (!acceptLanguage) {
    return DEFAULT_LOCALE;
  }
  const candidates = acceptLanguage
    .split(",")
    .map((part) => {
      const [rawTag, ...params] = part.trim().split(";");
      const qParam = params.find((p) => p.trim().startsWith("q="));
      const qValue = qParam ? Number.parseFloat(qParam.trim().slice(2)) : 1;
      return {
        tag: (rawTag ?? "").trim().toLowerCase(),
        q: Number.isFinite(qValue) ? qValue : 0,
      };
    })
    .sort((a, b) => b.q - a.q);

  for (const candidate of candidates) {
    const base = candidate.tag.split(/[-_]/)[0];
    if (isLocale(base)) {
      return base;
    }
  }
  return DEFAULT_LOCALE;
}
