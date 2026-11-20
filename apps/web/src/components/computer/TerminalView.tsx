/**
 * Lightweight streaming terminal output viewer with ANSI SGR styling and auto-scroll.
 *
 * Purpose: Render ordered terminal_output chunks from task-store safely without dangerouslySetInnerHTML.
 * Constraints: Zero `any`, XSS-safe React span rendering, Thai/English UI controls, < 220 LOC.
 */

"use client";

import { clsx } from "clsx";
import { Check, Copy, Lock, Terminal as TerminalIcon, Trash2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import type { Locale } from "@/i18n/config";
import type { TerminalLine } from "@/lib/event-reducer";
import { t } from "@/lib/i18n";
import { useTaskStore } from "@/stores/task-store";
import { useUiStore } from "@/stores/ui-store";

interface AnsiStyle {
  readonly fgClass?: string;
  readonly bgClass?: string;
  readonly bold?: boolean;
  readonly dim?: boolean;
  readonly italic?: boolean;
  readonly underline?: boolean;
}

interface AnsiSegment {
  readonly text: string;
  readonly style: AnsiStyle;
}

const ANSI_FG_MAP: Readonly<Record<number, string>> = {
  30: "text-zinc-900 dark:text-zinc-400", 31: "text-red-500", 32: "text-emerald-500",
  33: "text-amber-400", 34: "text-blue-400", 35: "text-fuchsia-400", 36: "text-cyan-400",
  37: "text-zinc-200", 90: "text-zinc-500", 91: "text-red-400", 92: "text-emerald-400",
  93: "text-amber-300", 94: "text-blue-300", 95: "text-fuchsia-300", 96: "text-cyan-300",
  97: "text-white",
};

const ANSI_BG_MAP: Readonly<Record<number, string>> = {
  40: "bg-zinc-950", 41: "bg-red-950/70", 42: "bg-emerald-950/70",
  43: "bg-amber-950/70", 44: "bg-blue-950/70", 45: "bg-fuchsia-950/70",
  46: "bg-cyan-950/70", 47: "bg-zinc-700",
};

// Matches ANSI CSI sequences (especially SGR ...m) cleanly without triggering no-control-regex.
const ESC = String.fromCharCode(0x1b);
const ANSI_CSI_RE = new RegExp(`${ESC}\\[([0-9;]*)([A-Za-z])`, "g");

function applySgrCodes(current: AnsiStyle, params: string): AnsiStyle {
  const codes = params.length === 0 ? [0] : params.split(";").map((n) => Number.parseInt(n, 10));
  let next: { -readonly [K in keyof AnsiStyle]: AnsiStyle[K] } = { ...current };
  for (const code of codes) {
    if (Number.isNaN(code) || code === 0) next = {};
    else if (code === 1) next.bold = true;
    else if (code === 2) next.dim = true;
    else if (code === 3) next.italic = true;
    else if (code === 4) next.underline = true;
    else if (code === 22) { delete next.bold; delete next.dim; }
    else if (code === 23) delete next.italic;
    else if (code === 24) delete next.underline;
    else if (code === 39) delete next.fgClass;
    else if (code === 49) delete next.bgClass;
    else if (ANSI_FG_MAP[code]) next.fgClass = ANSI_FG_MAP[code];
    else if (ANSI_BG_MAP[code]) next.bgClass = ANSI_BG_MAP[code];
  }
  return next;
}

/** Parse ANSI escape codes into styled React text segments while stripping control sequences. */
export function parseAnsiSegments(input: string): readonly AnsiSegment[] {
  const segments: AnsiSegment[] = [];
  let style: AnsiStyle = {};
  let cursor = 0;
  ANSI_CSI_RE.lastIndex = 0;

  let match = ANSI_CSI_RE.exec(input);
  while (match !== null) {
    if (match.index > cursor) {
      segments.push({ text: input.slice(cursor, match.index), style });
    }
    if (match[2] === "m") {
      style = applySgrCodes(style, match[1] ?? "");
    }
    cursor = match.index + match[0].length;
    match = ANSI_CSI_RE.exec(input);
  }
  if (cursor < input.length) {
    segments.push({ text: input.slice(cursor), style });
  }
  return segments;
}

/** Strip ANSI escape sequences for clipboard copy actions. */
export function stripAnsi(input: string): string {
  return parseAnsiSegments(input).map((seg) => seg.text).join("");
}

export interface TerminalViewProps {
  readonly lines?: readonly TerminalLine[];
  readonly locale?: Locale;
  readonly commandTitle?: string;
  readonly className?: string;
}

/** Ordered, ANSI-colored terminal output viewer with copy, clear-view, and auto-scroll controls. */
export function TerminalView({ lines: linesProp, locale: localeProp, commandTitle, className }: TerminalViewProps) {
  const storeLocale = useUiStore((s) => s.locale);
  const storeLines = useTaskStore((s) => s.execution.terminalLines);
  const locale = localeProp ?? storeLocale;

  const [autoScroll, setAutoScroll] = useState(true);
  const [clearedSeq, setClearedSeq] = useState(0);
  const [copied, setCopied] = useState(false);
  const scrollRef = useRef<HTMLPreElement>(null);

  const visibleLines = useMemo(() => {
    const source = linesProp ?? storeLines;
    return [...source].filter((line) => line.seq > clearedSeq).sort((a, b) => a.seq - b.seq);
  }, [linesProp, storeLines, clearedSeq]);

  useEffect(() => {
    if (!autoScroll || !scrollRef.current) return;
    scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [visibleLines, autoScroll]);

  const handleCopy = async () => {
    const plain = visibleLines.map((line) => stripAnsi(line.chunk)).join("");
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      await navigator.clipboard.writeText(plain).catch(() => undefined);
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const handleClear = () => {
    const latestSeq = visibleLines[visibleLines.length - 1]?.seq ?? clearedSeq;
    setClearedSeq(latestSeq);
  };

  const sessionLabel = commandTitle ?? visibleLines[0]?.sessionId ?? t("computer.tabs.terminal", locale);

  return (
    <section aria-label={t("computer.tabs.terminal", locale)} className={clsx("flex h-full flex-col overflow-hidden rounded-md border border-border bg-zinc-950 text-zinc-100", className)}>
      <header className="flex items-center justify-between gap-2 border-b border-zinc-800 bg-zinc-900/90 px-3 py-2 text-xs">
        <div className="flex min-w-0 items-center gap-2 text-zinc-300">
          <TerminalIcon className="h-3.5 w-3.5 shrink-0 text-emerald-400" aria-hidden="true" />
          <span className="truncate font-mono">{sessionLabel}</span>
        </div>

        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={() => setAutoScroll((prev) => !prev)}
            aria-pressed={autoScroll}
            className={clsx(
              "inline-flex items-center gap-1 rounded border px-2 py-1 text-[11px] transition-colors",
              autoScroll ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300" : "border-zinc-700 text-zinc-400 hover:text-zinc-200",
            )}
          >
            <Lock className="h-3 w-3" aria-hidden="true" />
            <span>{locale === "th" ? "เลื่อนอัตโนมัติ" : "Auto-scroll"}</span>
          </button>

          <button
            type="button"
            onClick={() => void handleCopy()}
            disabled={visibleLines.length === 0}
            className="inline-flex items-center gap-1 rounded border border-zinc-700 px-2 py-1 text-[11px] text-zinc-300 hover:bg-zinc-800 disabled:opacity-40"
          >
            {copied ? <Check className="h-3 w-3 text-emerald-400" aria-hidden="true" /> : <Copy className="h-3 w-3" aria-hidden="true" />}
            <span>{copied ? t("common.copied", locale) : t("computer.terminal.copyOutput", locale)}</span>
          </button>

          <button
            type="button"
            onClick={handleClear}
            disabled={visibleLines.length === 0}
            className="inline-flex items-center gap-1 rounded border border-zinc-700 px-2 py-1 text-[11px] text-zinc-300 hover:bg-zinc-800 disabled:opacity-40"
          >
            <Trash2 className="h-3 w-3" aria-hidden="true" />
            <span>{t("computer.terminal.clear", locale)}</span>
          </button>
        </div>
      </header>

      {visibleLines.length === 0 ? (
        <div className="flex flex-1 items-center justify-center p-6 text-xs text-zinc-500">
          {t("computer.terminal.empty", locale)}
        </div>
      ) : (
        <pre
          ref={scrollRef}
          className="flex-1 overflow-auto whitespace-pre-wrap break-words p-3 font-mono text-xs leading-relaxed"
        >
          {visibleLines.map((line) => (
            <span key={`${line.seq}-${line.stream}`} data-stream={line.stream} className={line.stream === "stderr" ? "text-red-400" : undefined}>
              {parseAnsiSegments(line.chunk).map((seg, idx) => (
                <span
                  key={idx}
                  className={clsx(seg.style.fgClass, seg.style.bgClass, seg.style.bold && "font-bold", seg.style.dim && "opacity-70", seg.style.italic && "italic", seg.style.underline && "underline")}
                >
                  {seg.text}
                </span>
              ))}
            </span>
          ))}
        </pre>
      )}
    </section>
  );
}
