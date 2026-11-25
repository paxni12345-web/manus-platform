/**
 * Right-to-left (RTL) locale detection and directional layout helpers.
 *
 * Purpose: Support `ar` and other RTL locales without layout breakage alongside LTR locales (`th`, `en`, ...).
 * Constraints: Zero `any`, pure functions, framework-agnostic for SSR and client components.
 */

export type TextDirection = "rtl" | "ltr";
export type LogicalSide = "start" | "end";
export type PhysicalSide = "left" | "right";

export const RTL_LOCALES: readonly string[] = ["ar", "he", "fa", "ur"] as const;

/** Normalize BCP-47 tags like `ar-SA` or `pt_BR` to lowercase primary language subtag. */
export function normalizeBaseLocale(locale: string): string {
  const cleaned = locale.trim().toLowerCase();
  if (!cleaned) {
    return "";
  }
  return cleaned.split(/[-_]/)[0] ?? "";
}

/** Return true when `locale` uses a right-to-left script. */
export function isRtlLocale(locale: string): boolean {
  const base = normalizeBaseLocale(locale);
  return RTL_LOCALES.includes(base);
}

/** Resolve HTML `dir` attribute (`"rtl"` or `"ltr"`) for `locale`. */
export function getTextDirection(locale: string): TextDirection {
  return isRtlLocale(locale) ? "rtl" : "ltr";
}

/** Map logical `"start" | "end"` to physical `"left" | "right"` for the active locale. */
export function flipLogicalSide(side: LogicalSide, locale: string): PhysicalSide {
  const rtl = isRtlLocale(locale);
  if (side === "start") {
    return rtl ? "right" : "left";
  }
  return rtl ? "left" : "right";
}

/** Build CSS logical Tailwind spacing utilities (`ms-*`, `me-*`, `ps-*`, `pe-*`). */
export function logicalSpacingClass(
  kind: "m" | "p",
  side: "s" | "e",
  size: number | string,
): string {
  return `${kind}${side}-${String(size)}`;
}
