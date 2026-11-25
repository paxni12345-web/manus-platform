/**
 * Locale fallback chain resolution and missing-key reporting.
 *
 * Ensures missing translation keys fall back gracefully and never render raw key paths.
 */

import { FALLBACK_LOCALE } from "./config";

export interface MessageTree {
  readonly [key: string]: string | MessageTree;
}

export type MissingKeyReporter = (key: string, locale: string) => void;

const DEFAULT_CHAIN_OVERRIDES: Readonly<Record<string, readonly string[]>> = {
  "zh-TW": ["zh-TW", "zh-CN", FALLBACK_LOCALE],
  "zh-HK": ["zh-HK", "zh-TW", "zh-CN", FALLBACK_LOCALE],
};

/** Build ordered fallback chain for a locale (e.g. zh-TW -> zh-CN -> en). */
export function buildFallbackChain(
  locale: string,
  overrides: Readonly<Record<string, readonly string[]>> = DEFAULT_CHAIN_OVERRIDES,
): readonly string[] {
  const custom = overrides[locale];
  if (custom) {
    return custom;
  }
  const chain: string[] = [locale];
  const base = locale.split(/[-_]/)[0];
  if (base && base !== locale) {
    chain.push(base);
  }
  if (!chain.includes(FALLBACK_LOCALE)) {
    chain.push(FALLBACK_LOCALE);
  }
  return chain;
}

function lookupKey(tree: MessageTree | undefined, key: string): string | null {
  if (!tree) {
    return null;
  }
  const direct = tree[key];
  if (typeof direct === "string") {
    return direct;
  }
  let current: string | MessageTree | undefined = tree;
  for (const segment of key.split(".")) {
    if (!current || typeof current === "string") {
      return null;
    }
    current = current[segment];
  }
  return typeof current === "string" ? current : null;
}

function interpolate(
  template: string,
  params?: Readonly<Record<string, string | number>>,
): string {
  if (!params) {
    return template;
  }
  return template.replace(/\{([a-zA-Z_][a-zA-Z0-9_]*)\}/g, (full, name) => {
    const val = params[name];
    return val === undefined ? full : String(val);
  });
}

function humanizeKey(key: string): string {
  const tail = key.split(".").pop() ?? key;
  const spaced = tail
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .trim();
  if (!spaced) {
    return "";
  }
  return spaced.charAt(0).toUpperCase() + spaced.slice(1).toLowerCase();
}

export interface TranslateOptions {
  readonly params?: Readonly<Record<string, string | number>>;
  readonly defaultText?: string;
  readonly onMissing?: MissingKeyReporter;
}

/** Resolve a translation key across fallback catalogs without exposing raw keys. */
export function translateWithFallback(
  key: string,
  catalogs: Readonly<Record<string, MessageTree>>,
  locale: string,
  options?: TranslateOptions,
): string {
  const chain = buildFallbackChain(locale);
  for (let i = 0; i < chain.length; i += 1) {
    const candidate = chain[i];
    if (!candidate) {
      continue;
    }
    const found = lookupKey(catalogs[candidate], key);
    if (found !== null) {
      if (i > 0) {
        options?.onMissing?.(key, locale);
      }
      return interpolate(found, options?.params);
    }
  }
  options?.onMissing?.(key, locale);
  return options?.defaultText ?? humanizeKey(key);
}
