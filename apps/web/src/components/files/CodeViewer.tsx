/**
 * Syntax-highlighted read-only code viewer powered by Shiki with line numbers and plain fallback.
 *
 * Purpose: Display source files safely using React token spans (zero dangerouslySetInnerHTML).
 * Constraints: Unknown languages fall back deterministically to plain ("text") mode, < 170 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Check, Copy } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { bundledLanguages, bundledLanguagesAlias, codeToTokens } from "shiki";

import { Button } from "@/components/ui/Button";
import type { Locale } from "@/i18n/config";
import { getLanguageForFile } from "@/lib/file-icons";
import { t } from "@/lib/i18n";
import { useUiStore } from "@/stores/ui-store";

export interface TokenSpan {
  readonly content: string;
  readonly color?: string;
}

export type CodeHighlighter = (
  code: string,
  lang: string,
  theme: "github-light" | "github-dark",
) => Promise<readonly (readonly TokenSpan[])[]>;

export interface CodeViewerProps {
  readonly code: string;
  readonly language?: string;
  readonly filename?: string;
  readonly showLineNumbers?: boolean;
  readonly highlighter?: CodeHighlighter;
  readonly locale?: Locale;
  readonly className?: string;
}

const PLAIN_ALIASES = new Set(["", "plain", "plaintext", "text", "txt"]);

/** Resolve an explicit language or filename extension to a bundled Shiki grammar or "text". */
export function normalizeCodeLanguage(language?: string, filename?: string): string {
  const candidate = (language?.trim() || (filename ? getLanguageForFile(filename) : "")).toLowerCase();
  if (PLAIN_ALIASES.has(candidate)) return "text";
  if (candidate in bundledLanguages || candidate in bundledLanguagesAlias) {
    return candidate;
  }
  return "text";
}

async function defaultHighlightCode(
  code: string,
  lang: string,
  theme: "github-light" | "github-dark",
): Promise<readonly (readonly TokenSpan[])[]> {
  const result = await codeToTokens(code, {
    lang: lang as Parameters<typeof codeToTokens>[1]["lang"],
    theme,
  });
  return result.tokens.map((line) =>
    line.map((token) => ({ content: token.content, color: token.color })),
  );
}

/** Read-only source code viewer with Shiki token highlighting, line numbers, and copy support. */
export function CodeViewer({
  code,
  language,
  filename,
  showLineNumbers = true,
  highlighter = defaultHighlightCode,
  locale: localeProp,
  className,
}: CodeViewerProps) {
  const storeLocale = useUiStore((state) => state.locale);
  const theme = useUiStore((state) => state.theme);
  const locale = localeProp ?? storeLocale;

  const resolvedLang = useMemo(() => normalizeCodeLanguage(language, filename), [language, filename]);
  const plainLines = useMemo<readonly (readonly TokenSpan[])[]>(
    () => code.split("\n").map((line) => [{ content: line }]),
    [code],
  );

  const [tokensByLine, setTokensByLine] = useState<readonly (readonly TokenSpan[])[]>(plainLines);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setTokensByLine(plainLines);
    if (resolvedLang === "text") return;

    let cancelled = false;
    const isDark =
      theme === "dark" ||
      (theme === "system" &&
        typeof window !== "undefined" &&
        typeof window.matchMedia === "function" &&
        window.matchMedia("(prefers-color-scheme: dark)").matches);
    const shikiTheme = isDark ? "github-dark" : "github-light";

    void highlighter(code, resolvedLang, shikiTheme)
      .then((lines) => {
        if (!cancelled) setTokensByLine(lines);
      })
      .catch(() => {
        if (!cancelled) setTokensByLine(plainLines);
      });

    return () => {
      cancelled = true;
    };
  }, [code, highlighter, plainLines, resolvedLang, theme]);

  const handleCopy = async (): Promise<void> => {
    try {
      await navigator.clipboard?.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div
      data-language={resolvedLang}
      className={clsx("overflow-hidden rounded-lg border border-border bg-surface", className)}
    >
      <div className="flex items-center justify-between border-b border-border bg-surface-elevated px-3 py-2">
        <div className="flex min-w-0 items-center gap-2">
          {filename && <span className="truncate font-mono text-xs text-text">{filename}</span>}
          <span className="rounded bg-surface px-1.5 py-0.5 font-mono text-[11px] uppercase text-text-muted">
            {resolvedLang === "text" ? "plain" : resolvedLang}
          </span>
        </div>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          leftIcon={copied ? <Check className="h-3.5 w-3.5 text-success" /> : <Copy className="h-3.5 w-3.5" />}
          onClick={() => void handleCopy()}
        >
          {copied ? t("common.copied", locale) : t("common.copy", locale)}
        </Button>
      </div>

      <div className="overflow-x-auto p-3 font-mono text-xs leading-relaxed">
        <table className="w-full border-collapse">
          <tbody>
            {tokensByLine.map((line, lineIdx) => (
              <tr key={lineIdx} className="align-top hover:bg-surface-elevated/50">
                {showLineNumbers && (
                  <td
                    aria-hidden="true"
                    className="w-10 select-none pr-3 text-right text-text-muted/70"
                  >
                    {lineIdx + 1}
                  </td>
                )}
                <td className="whitespace-pre text-text">
                  {line.length === 0 ? " " : line.map((tok, idx) => (
                    <span key={idx} style={tok.color ? { color: tok.color } : undefined}>
                      {tok.content}
                    </span>
                  ))}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
