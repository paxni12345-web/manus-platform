/**
 * Translation, English-fallback resolution, pluralization, and key-parity helpers.
 *
 * Purpose: Provide deterministic i18n lookup across Thai (default) and English dictionaries.
 * Supports dot-notation keys, placeholder interpolation, ICU plural blocks, and parity audits.
 */

import { DEFAULT_LOCALE, FALLBACK_LOCALE, type Locale } from "@/i18n/config";
import enMessages from "@/i18n/messages/en.json";
import thMessages from "@/i18n/messages/th.json";

export interface MessageTree {
  readonly [key: string]: string | MessageTree;
}

export type TranslationParams = Readonly<Record<string, string | number>>;

export interface PluralForms {
  readonly zero?: string;
  readonly one?: string;
  readonly other: string;
}

export interface KeyParityDiff {
  readonly missingInTarget: string[];
  readonly extraInTarget: string[];
  readonly typeMismatches: string[];
  readonly placeholderMismatches: string[];
}

export const MESSAGES: Readonly<Record<Locale, MessageTree>> = { th: thMessages, en: enMessages };

function isMessageTree(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** Return the message dictionary for a given locale, defaulting to Thai ("th"). */
export function getMessages(locale: Locale = DEFAULT_LOCALE): MessageTree {
  return MESSAGES[locale] ?? MESSAGES[DEFAULT_LOCALE];
}

function lookupRaw(tree: MessageTree | undefined, key: string): string | undefined {
  if (!tree || !key) return undefined;
  let current: string | MessageTree | undefined = tree;
  for (const segment of key.split(".")) {
    if (!current || typeof current === "string") return undefined;
    current = current[segment];
  }
  return typeof current === "string" ? current : undefined;
}

/** Resolve raw template string for key in locale, falling back to English ("en") then default. */
export function resolveMessage(
  key: string,
  locale: Locale = DEFAULT_LOCALE,
  overrides?: Partial<Record<Locale, MessageTree>>,
): string | undefined {
  const primary = lookupRaw(overrides?.[locale] ?? MESSAGES[locale], key);
  if (primary !== undefined) return primary;
  if (locale !== FALLBACK_LOCALE) {
    const fallback = lookupRaw(overrides?.[FALLBACK_LOCALE] ?? MESSAGES[FALLBACK_LOCALE], key);
    if (fallback !== undefined) return fallback;
  }
  return locale !== DEFAULT_LOCALE
    ? lookupRaw(overrides?.[DEFAULT_LOCALE] ?? MESSAGES[DEFAULT_LOCALE], key)
    : undefined;
}

function findMatchingBrace(text: string, openIdx: number): number {
  let depth = 1;
  let idx = openIdx + 1;
  while (idx < text.length && depth > 0) {
    if (text[idx] === "{") depth += 1;
    else if (text[idx] === "}") depth -= 1;
    idx += 1;
  }
  return depth === 0 ? idx - 1 : -1;
}

function parsePluralBranches(body: string): Map<string, string> {
  const cases = new Map<string, string>();
  let idx = 0;
  while (idx < body.length) {
    while (idx < body.length && /\s/.test(body[idx] ?? "")) idx += 1;
    const keyStart = idx;
    while (idx < body.length && !/[\s{]/.test(body[idx] ?? "")) idx += 1;
    const selector = body.slice(keyStart, idx);
    while (idx < body.length && /\s/.test(body[idx] ?? "")) idx += 1;
    if (!selector || body[idx] !== "{") break;
    const closeIdx = findMatchingBrace(body, idx);
    if (closeIdx === -1) break;
    cases.set(selector, body.slice(idx + 1, closeIdx));
    idx = closeIdx + 1;
  }
  return cases;
}

function resolvePluralCase(branchBody: string, count: number, locale: Locale): string {
  const cases = parsePluralBranches(branchBody);
  const exactKey = `=${count}`;
  if (cases.has(exactKey)) return cases.get(exactKey) ?? "";
  const rule = new Intl.PluralRules(locale === "th" ? "th-TH" : "en-US").select(count);
  return cases.get(rule) ?? cases.get("other") ?? "";
}

function expandPluralBlocks(template: string, params: TranslationParams, locale: Locale): string {
  let out = "";
  let i = 0;
  while (i < template.length) {
    if (template[i] !== "{") {
      out += template[i];
      i += 1;
      continue;
    }
    const closeIdx = findMatchingBrace(template, i);
    if (closeIdx === -1) {
      out += template.slice(i);
      break;
    }
    const inner = template.slice(i + 1, closeIdx);
    const match = /^([a-zA-Z_]\w*),\s*plural,\s*([\s\S]+)$/.exec(inner);
    const rawCount = match?.[1] ? params[match[1]] : undefined;
    out +=
      match?.[2] && typeof rawCount === "number"
        ? resolvePluralCase(match[2], rawCount, locale)
        : template.slice(i, closeIdx + 1);
    i = closeIdx + 1;
  }
  return out;
}

/** Interpolate `{name}` placeholders and simple `{count, plural, ...}` expressions. */
export function interpolate(
  template: string,
  params?: TranslationParams,
  locale: Locale = DEFAULT_LOCALE,
): string {
  if (!params) return template;
  const withPlurals = expandPluralBlocks(template, params, locale);
  return withPlurals.replace(/\{([a-zA-Z_]\w*)\}/g, (full, key: string) => {
    const value = params[key];
    return value !== undefined ? String(value) : full;
  });
}

/** Translate a dot-notation key with English fallback and optional parameter interpolation. */
export function t(
  key: string,
  locale: Locale = DEFAULT_LOCALE,
  params?: TranslationParams,
  overrides?: Partial<Record<Locale, MessageTree>>,
): string {
  const template = resolveMessage(key, locale, overrides);
  return template === undefined ? key : interpolate(template, params, locale);
}

/** Bind a locale (and optional dictionary overrides) to a reusable translator function. */
export function createTranslator(
  locale: Locale = DEFAULT_LOCALE,
  overrides?: Partial<Record<Locale, MessageTree>>,
): (key: string, params?: TranslationParams) => string {
  return (key: string, params?: TranslationParams) => t(key, locale, params, overrides);
}

/** Select and interpolate a locale-aware plural form using Intl.PluralRules. */
export function pluralize(
  locale: Locale,
  count: number,
  forms: PluralForms,
  params?: TranslationParams,
): string {
  if (count === 0 && forms.zero !== undefined) {
    return interpolate(forms.zero, { ...params, count }, locale);
  }
  const category = new Intl.PluralRules(locale === "th" ? "th-TH" : "en-US").select(count);
  const template = category === "one" && forms.one !== undefined ? forms.one : forms.other;
  return interpolate(template, { ...params, count }, locale);
}

/** Recursively collect all dot-separated leaf paths in a message dictionary. */
export function collectMessageKeys(tree: Record<string, unknown>, prefix = ""): string[] {
  const keys: string[] = [];
  for (const key of Object.keys(tree).sort()) {
    const fullKey = prefix ? `${prefix}.${key}` : key;
    const value = tree[key];
    keys.push(...(isMessageTree(value) ? collectMessageKeys(value, fullKey) : [fullKey]));
  }
  return keys;
}

function extractPlaceholderNames(template: string): string[] {
  const names = new Set<string>();
  const icuRegex = /\{([a-zA-Z_]\w*)(?:,|\})/g;
  for (let m = icuRegex.exec(template); m; m = icuRegex.exec(template)) {
    if (m[1]) names.add(m[1]);
  }
  return [...names].sort();
}

/** Compare two message dictionaries for 100% recursive key, type, and placeholder parity. */
export function findKeyParityDiff(
  source: Record<string, unknown>,
  target: Record<string, unknown>,
  prefix = "",
): KeyParityDiff {
  const missingInTarget: string[] = [];
  const extraInTarget: string[] = [];
  const typeMismatches: string[] = [];
  const placeholderMismatches: string[] = [];

  const walk = (src: Record<string, unknown>, tgt: Record<string, unknown>, path: string): void => {
    for (const key of Object.keys(src)) {
      const fullKey = path ? `${path}.${key}` : key;
      if (!(key in tgt)) {
        missingInTarget.push(fullKey);
        continue;
      }
      const [sVal, tVal] = [src[key], tgt[key]];
      if (isMessageTree(sVal) && isMessageTree(tVal)) {
        walk(sVal, tVal, fullKey);
      } else if (typeof sVal === "string" && typeof tVal === "string") {
        const [sVars, tVars] = [extractPlaceholderNames(sVal).join(","), extractPlaceholderNames(tVal).join(",")];
        if (sVars !== tVars) placeholderMismatches.push(`${fullKey} (${sVars} vs ${tVars})`);
      } else {
        typeMismatches.push(fullKey);
      }
    }
    for (const key of Object.keys(tgt)) {
      if (!(key in src)) extraInTarget.push(path ? `${path}.${key}` : key);
    }
  };

  walk(source, target, prefix);
  return { missingInTarget, extraInTarget, typeMismatches, placeholderMismatches };
}
