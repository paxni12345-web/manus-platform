/**
 * Citation link and inline span parser.
 *
 * Purpose: Parse inline `[1]`, `[2]` citation markers in assistant responses
 * and match them against structured source references.
 */

export interface CitationRef {
  readonly id: string;
  readonly index: number;
  readonly title: string;
  readonly url: string;
  readonly snippet?: string;
  readonly source?: string;
}

export interface CitationSegment {
  readonly type: "text" | "citation";
  readonly value: string;
  readonly citation?: CitationRef;
}

export interface ParsedCitationsResult {
  readonly segments: readonly CitationSegment[];
  readonly citations: readonly CitationRef[];
}

const CITATION_RE = /\[(\d+)\]/g;

/** Parse inline `[n]` citation markers and resolve them against known sources. */
export function parseCitations(
  text: string,
  sources: readonly CitationRef[] = [],
): ParsedCitationsResult {
  const byIndex = new Map<number, CitationRef>();
  for (const src of sources) {
    byIndex.set(src.index, src);
  }

  const segments: CitationSegment[] = [];
  const used = new Map<number, CitationRef>();
  let lastIdx = 0;

  for (const match of text.matchAll(CITATION_RE)) {
    const full = match[0];
    const numStr = match[1];
    const start = match.index ?? 0;
    const indexNum = Number.parseInt(numStr ?? "", 10);
    const ref = byIndex.get(indexNum);

    if (!ref) {
      continue;
    }
    if (start > lastIdx) {
      segments.push({ type: "text", value: text.slice(lastIdx, start) });
    }
    segments.push({ type: "citation", value: full, citation: ref });
    used.set(ref.index, ref);
    lastIdx = start + full.length;
  }

  if (lastIdx < text.length) {
    segments.push({ type: "text", value: text.slice(lastIdx) });
  }

  return {
    segments,
    citations: Array.from(used.values()).sort((a, b) => a.index - b.index),
  };
}
