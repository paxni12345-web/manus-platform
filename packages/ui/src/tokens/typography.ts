/**
 * Typography tokens with Thai + Latin font stacks and generous line-heights
 * so Thai upper/lower vowels (สระบน/ล่าง) and tone marks (วรรณยุกต์) never clip.
 */

export interface TypeScaleEntry {
  fontSize: string;
  lineHeight: number;
  letterSpacing: string;
  fontWeight: number;
}

export const fontFamilies = {
  sans: [
    "Noto Sans Thai",
    "Sarabun",
    "Inter",
    "system-ui",
    "-apple-system",
    "sans-serif",
  ].join(", "),
  mono: [
    "JetBrains Mono",
    "Fira Code",
    "ui-monospace",
    "SFMono-Regular",
    "monospace",
  ].join(", "),
} as const;

export const typeScale: Record<
  "xs" | "sm" | "base" | "lg" | "xl" | "2xl" | "3xl",
  TypeScaleEntry
> = {
  xs: { fontSize: "0.75rem", lineHeight: 1.5, letterSpacing: "0em", fontWeight: 400 },
  sm: { fontSize: "0.875rem", lineHeight: 1.55, letterSpacing: "0em", fontWeight: 400 },
  base: { fontSize: "1rem", lineHeight: 1.65, letterSpacing: "0em", fontWeight: 400 },
  lg: { fontSize: "1.125rem", lineHeight: 1.6, letterSpacing: "-0.005em", fontWeight: 500 },
  xl: { fontSize: "1.25rem", lineHeight: 1.55, letterSpacing: "-0.01em", fontWeight: 600 },
  "2xl": { fontSize: "1.5rem", lineHeight: 1.45, letterSpacing: "-0.015em", fontWeight: 600 },
  "3xl": { fontSize: "1.875rem", lineHeight: 1.4, letterSpacing: "-0.02em", fontWeight: 700 },
};

/**
 * Counts user-perceived characters (grapheme clusters) using Intl.Segmenter.
 * Prevents overcounting Thai combining vowels and tone marks (e.g., "น้ำ" = 2 graphemes, not 3 code units).
 */
export function countGraphemes(text: string, locale = "th"): number {
  if (!text) return 0;
  if (typeof Intl !== "undefined" && "Segmenter" in Intl) {
    const segmenter = new Intl.Segmenter(locale, { granularity: "grapheme" });
    let count = 0;
    for (const _ of segmenter.segment(text)) {
      count += 1;
    }
    return count;
  }
  return Array.from(text).length;
}
