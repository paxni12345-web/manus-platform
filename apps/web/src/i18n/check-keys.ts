/**
 * Strict i18n key and placeholder parity checker across all supported locales.
 *
 * Purpose: Verify that base catalogs (th, en, ja, zh-CN, id, vi, ms) and
 * extension catalogs (ext/th, ext/en) share identical key trees and placeholders.
 */

import enMessages from "./messages/en.json";
import extEnMessages from "./messages/ext/en.json";
import extThMessages from "./messages/ext/th.json";
import idMessages from "./messages/id.json";
import jaMessages from "./messages/ja.json";
import msMessages from "./messages/ms.json";
import thMessages from "./messages/th.json";
import viMessages from "./messages/vi.json";
import zhCnMessages from "./messages/zh-CN.json";

export interface MessageNode {
  readonly [key: string]: string | MessageNode;
}

export interface LocaleParityReport {
  readonly locale: string;
  readonly missingKeys: readonly string[];
  readonly extraKeys: readonly string[];
  readonly placeholderMismatches: readonly string[];
  readonly ok: boolean;
}

function flattenKeys(node: MessageNode, prefix = ""): Map<string, string> {
  const out = new Map<string, string>();
  for (const [key, value] of Object.entries(node)) {
    const fullKey = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") {
      out.set(fullKey, value);
    } else if (value && typeof value === "object") {
      for (const [k, v] of flattenKeys(value, fullKey)) {
        out.set(k, v);
      }
    }
  }
  return out;
}

function extractPlaceholders(template: string): string[] {
  const matches = template.match(/\{([a-zA-Z][a-zA-Z0-9_]*)(?:,|\})/g) ?? [];
  return Array.from(new Set(matches.map((m) => m.slice(1, -1)))).sort();
}

/** Compare a target message tree against a reference tree for key & placeholder parity. */
export function diffMessageTrees(
  locale: string,
  reference: MessageNode,
  target: MessageNode,
): LocaleParityReport {
  const refMap = flattenKeys(reference);
  const tgtMap = flattenKeys(target);

  const missingKeys: string[] = [];
  const extraKeys: string[] = [];
  const placeholderMismatches: string[] = [];

  for (const [key, refVal] of refMap) {
    const tgtVal = tgtMap.get(key);
    if (tgtVal === undefined) {
      missingKeys.push(key);
      continue;
    }
    const refPh = extractPlaceholders(refVal).join(",");
    const tgtPh = extractPlaceholders(tgtVal).join(",");
    if (refPh !== tgtPh) {
      placeholderMismatches.push(key);
    }
  }

  for (const key of tgtMap.keys()) {
    if (!refMap.has(key)) {
      extraKeys.push(key);
    }
  }

  return {
    locale,
    missingKeys,
    extraKeys,
    placeholderMismatches,
    ok:
      missingKeys.length === 0 &&
      extraKeys.length === 0 &&
      placeholderMismatches.length === 0,
  };
}

export const ALL_BASE_LOCALES: Readonly<Record<string, MessageNode>> = {
  th: thMessages,
  en: enMessages,
  ja: jaMessages,
  "zh-CN": zhCnMessages,
  id: idMessages,
  vi: viMessages,
  ms: msMessages,
};

export const ALL_EXT_LOCALES: Readonly<Record<string, MessageNode>> = {
  "ext/th": extThMessages,
  "ext/en": extEnMessages,
};

/** Run parity checks across all 7 base locales and 2 extension locales. */
export function checkAllLocaleParity(): {
  readonly ok: boolean;
  readonly reports: readonly LocaleParityReport[];
} {
  const reports: LocaleParityReport[] = [];
  for (const [locale, tree] of Object.entries(ALL_BASE_LOCALES)) {
    if (locale === "en") continue;
    reports.push(diffMessageTrees(locale, enMessages, tree));
  }
  reports.push(diffMessageTrees("ext/th", extEnMessages, extThMessages));
  return {
    ok: reports.every((r) => r.ok),
    reports,
  };
}
