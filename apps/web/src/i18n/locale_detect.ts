/**
 * Locale detection following precedence: cookie -> account -> Accept-Language -> default.
 */

import { DEFAULT_LOCALE, isLocale, type Locale } from "./config";

export interface LocaleDetectionInput {
  readonly cookieLocale?: string | null;
  readonly accountLocale?: string | null;
  readonly acceptLanguage?: string | null;
  readonly defaultLocale?: Locale;
}

function trySupported(raw: string | null | undefined): Locale | null {
  if (!raw) {
    return null;
  }
  const base = raw.trim().toLowerCase().split(/[-_]/)[0];
  return isLocale(base) ? base : null;
}

function parseAcceptLanguage(header: string | null | undefined): Locale | null {
  if (!header) {
    return null;
  }
  const ranked = header
    .split(",")
    .map((part) => {
      const [rawTag, ...params] = part.trim().split(";");
      const qParam = params.find((p) => p.trim().startsWith("q="));
      const qValue = qParam ? Number.parseFloat(qParam.trim().slice(2)) : 1;
      return {
        tag: (rawTag ?? "").trim(),
        q: Number.isFinite(qValue) ? qValue : 0,
      };
    })
    .filter((entry) => entry.q > 0 && entry.tag.length > 0)
    .sort((a, b) => b.q - a.q);

  for (const entry of ranked) {
    const matched = trySupported(entry.tag);
    if (matched) {
      return matched;
    }
  }
  return null;
}

/** Detect active locale from cookie, then account preference, then Accept-Language, else default. */
export function detectLocale(input: LocaleDetectionInput): Locale {
  return (
    trySupported(input.cookieLocale) ??
    trySupported(input.accountLocale) ??
    parseAcceptLanguage(input.acceptLanguage) ??
    input.defaultLocale ??
    DEFAULT_LOCALE
  );
}
